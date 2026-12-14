"""Offline checks for the AgentSocket group. No model, key or COM connection needed."""
import argparse
import json
from pathlib import Path
import re
import runpy
import shlex
import shutil
from unittest.mock import patch

import pytest


SKILLS = Path(__file__).resolve().parents[1] / "skills"
INSPECT = SKILLS / "agentsocket-inspect"
RELEASE = runpy.run_path(str(SKILLS / "agentsocket-release/scripts/sync_skills.py"))
GROUPS = RELEASE["GROUPS"]
READS = [op for _, reads, _ in GROUPS for op in reads.split()]
WRITES = [op for _, _, writes in GROUPS for op in writes.split()]
EXTENSIONS = [op for _, r, w in GROUPS[1:] for op in (r + " " + w).split()]


def test_group_and_generated_matrix_share_the_same_release():
    versions = []
    for name in RELEASE["SKILLS"]:
        text = (SKILLS / f"agentsocket-{name}/SKILL.md").read_text(encoding="utf-8")
        versions.append(RELEASE["VERSION_LINE"].search(text)[1])
    assert len(set(versions)) == 1
    matrix = (INSPECT / "references/capabilities.md").read_text(encoding="utf-8")
    assert matrix == RELEASE["capabilities"](versions[0])


def test_every_socket_operation_has_a_parseable_skill_example():
    cli = runpy.run_path(str(INSPECT / "scripts/agent_socket.py"))
    with patch.object(argparse.ArgumentParser, "parse_args", lambda parser: parser):
        parser = cli["arguments"]()
    operations = set(READS + WRITES)
    choices = next(action.choices for action in parser._actions if action.dest == "op")
    assert set(choices) == operations | {"init-key"}
    covered = set()
    for path in SKILLS.glob("agentsocket-*/SKILL.md"):
        for example in re.findall(r"`py agent_socket\.py ([^`\n]+)`", path.read_text(encoding="utf-8")):
            if example != "--help":
                covered.add(parser.parse_args(shlex.split(example)).op)
    assert covered == operations


def test_exporter_stops_at_status_on_legacy_component(monkeypatch):
    monkeypatch.syspath_prepend(str(INSPECT / "scripts"))
    exporter = runpy.run_path(str(INSPECT / "scripts/browse_members.py"))

    class LegacyBridge:
        def request(self, op):
            assert op == "status"
            return {"ok": True, "protocol": 1, "extensions": ["liblist", "framelist", "instantiate"]}

    with pytest.raises(RuntimeError):
        exporter["capture"](LegacyBridge(), "Station")


def test_watcher_respects_advertised_capabilities(monkeypatch):
    monkeypatch.syspath_prepend(str(INSPECT / "scripts"))
    sample = runpy.run_path(str(INSPECT / "scripts/watch_agent.py"))["sample"]
    status = dict(ok=True, root=".Model", rootUuid="id", bridge=".Model.Socket", extensions=[])
    assert sample(None, status)["source"] == "status"

    class Bridge:
        def request(self, op, **args):
            if op == "health":
                return dict(status, historyAvailable=True, latest=5)
            assert op == "errors" and args == {"after": 4}
            return dict(status, items=[{"seq": 5}], latest=5, truncated=False, cursorAhead=False)

    result = sample(Bridge(), dict(status, extensions=["health", "errors"]), cursor=4)
    assert result["newErrors"] == [{"seq": 5}]
    assert result["simulationError"] is None


def dispatch(reads=READS, writes=WRITES, extensions=EXTENSIONS):
    return f'''switch op
case "status"
    reply["version"] := "9.9.1"
    reply["extensions"] := {json.dumps(extensions)}
case {json.dumps([s for s in reads if s != "status"])[1:-1]}
case {json.dumps(writes)[1:-1]}
    if not canEdit
        return ASFail("read_only")
    end
else
    return ASFail("unknown_op")
end'''


def test_sync_refuses_unreviewed_extensions_and_permission_changes():
    check = RELEASE["check_commands"]
    with pytest.raises(ValueError, match="newOp"):
        check(dispatch(extensions=EXTENSIONS + ["newOp"]))
    with pytest.raises(ValueError, match="setcell"):
        check(dispatch(READS + ["setcell"], [s for s in WRITES if s != "setcell"]))


def test_patch_release_sync_is_scoped_and_idempotent(tmp_path):
    source, skills = tmp_path / "component", tmp_path / "skills"
    (source / "simtalk").mkdir(parents=True)
    (source / "simtalk/ASDispatch.simtalk").write_text(dispatch(), encoding="utf-8")
    (source / "README.md").write_text("## v9.9.1 维护版\n", encoding="utf-8")
    for name in RELEASE["CLIENTS"]:
        shutil.copyfile(INSPECT / "scripts" / name, source / name)
    (source / ".agentsocket.key").write_text("dummy", encoding="utf-8")
    (source / "private.spp").touch()
    for name in RELEASE["SKILLS"]:
        folder = skills / f"agentsocket-{name}"
        folder.mkdir(parents=True)
        shutil.copyfile(SKILLS / folder.name / "SKILL.md", folder / "SKILL.md")
    target = skills / "agentsocket-inspect"
    original = (target / "SKILL.md").read_text(encoding="utf-8")
    sync = RELEASE["sync"]
    assert sync(source, skills) == 1
    assert not (target / "scripts").exists()
    assert sync(source, skills, update=True) == 0
    assert sync(source, skills) == 0
    updated = (target / "SKILL.md").read_text(encoding="utf-8")
    assert RELEASE["VERSION_LINE"].search(updated)[1] == "9.9.1"
    assert updated.split("---", 2)[2] == original.split("---", 2)[2]
    assert {p.name for p in skills.rglob("*") if p.is_file()} == {
        "SKILL.md", "agent_socket.py", "browse_members.py", "watch_agent.py", "table_io.py",
        "run_experiment.py", "agent_batch.py", "spp_backup.py", "capabilities.md"
    }
    (source / "agent_socket.py").write_text("# " + "a" * 64, encoding="utf-8")
    prior_client = (target / "scripts/agent_socket.py").read_bytes()
    with pytest.raises(ValueError, match="agent_socket.py"):
        sync(source, skills, update=True)
    assert (target / "scripts/agent_socket.py").read_bytes() == prior_client
    (source / "README.md").write_text("## v9.9.2 维护版\n", encoding="utf-8")
    with pytest.raises(ValueError, match="ASDispatch"):
        sync(source, skills, update=True)


def test_transaction_and_run_helpers_stop_on_legacy_bridge(monkeypatch):
    monkeypatch.syspath_prepend(str(INSPECT / "scripts"))
    batch = runpy.run_path(str(INSPECT / "scripts/agent_batch.py"))
    runner = runpy.run_path(str(INSPECT / "scripts/run_experiment.py"))

    class Legacy:
        def request(self, op, **params):
            assert op == "status" and not params
            return {"ok": True, "extensions": ["getmany", "status"]}

    with pytest.raises(ValueError):
        batch["prepare"](Legacy(), [dict(op="set", path="X", attr="Label", value="demo")])
    with pytest.raises(ValueError):
        runner["experiment"](Legacy(), ["X"], end=20, apply=True)


def test_backup_helper_does_not_overwrite_or_restore_tampered_copies(tmp_path):
    backup = runpy.run_path(str(INSPECT / "scripts/spp_backup.py"))
    sample, snapshot, copy = [tmp_path / name for name in ("sample.spp", "snapshot.spp", "copy.spp")]
    sample.write_bytes(backup["OLE_HEADER"] + bytes(1024))
    backup["make_copy"](sample, snapshot)
    with pytest.raises(FileExistsError):
        backup["make_copy"](snapshot, sample, restore=True)
    snapshot.write_bytes(snapshot.read_bytes() + b"changed")
    with pytest.raises(ValueError):
        backup["make_copy"](snapshot, copy, restore=True)
    assert not copy.exists()

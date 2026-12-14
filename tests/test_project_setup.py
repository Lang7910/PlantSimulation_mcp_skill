"""No Plant Simulation, pywin32 or network required."""

import hashlib
import json
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

import setup_project
from ps_mcp.live import Target, client

ROOT = Path(__file__).resolve().parents[1]


def saved_model(tmp_path):
    model = tmp_path / "项目 A.spp"
    model.write_bytes(b"fixture")
    return model


def test_setup_is_idempotent_stdlib_only_and_never_outputs_secret(tmp_path):
    model = saved_model(tmp_path)
    for expected in ("created", "existing"):
        run = subprocess.run(
            [sys.executable, "-B", "-S", str(ROOT / "setup_project.py"), str(model)],
            cwd=tmp_path,
            capture_output=True,
            check=True,
        )
        data = json.loads(run.stdout)
        assert data["ok"] and data["key"] == expected
        assert Path(data["component"]).is_file()
        key = tmp_path / ".agentsocket.key"
        if expected == "created":
            original = key.read_bytes()
        assert len(original) == 64 and original == key.read_bytes()
        assert original not in run.stdout + run.stderr
    assert model.read_bytes() == b"fixture"
    assert set(tmp_path.iterdir()) == {key, model}


def test_check_never_creates_key_or_uses_wrong_path(tmp_path, capsys):
    model = saved_model(tmp_path)
    key = tmp_path / ".agentsocket.key"
    assert setup_project.main([str(model), "--check"]) == 1
    assert setup_project.main([str(tmp_path / "missing.spp")]) == 1
    assert setup_project.main([str(model), "--timeout", "nan"]) == 1
    assert setup_project.main([str(model), "--port", "-1"]) == 1
    snapshot = tmp_path / "input.psfm"
    snapshot.mkdir()
    assert setup_project.main([str(snapshot)]) == 1
    assert not key.exists()
    key.write_text("invalid-key-data", encoding="ascii")
    assert setup_project.main([str(model)]) == 1
    assert "invalid-key-data" not in capsys.readouterr().out
    assert key.read_text(encoding="ascii") == "invalid-key-data"


def test_optional_mcp_configuration_is_only_printed(tmp_path, capsys):
    model = saved_model(tmp_path)
    assert setup_project.main([str(model), "--mcp-config", "--read-only", "--port", "31512"]) == 0
    result = json.loads(capsys.readouterr().out)
    server = result["mcpServers"]["plant-simulation"]
    assert server == {
        "command": "ps-mcp",
        "args": [
            "--model",
            str(model.resolve()),
            "--port",
            "31512",
            "--timeout",
            "5.0",
            "--read-only",
        ],
    }
    assert list(tmp_path.iterdir()) == [model]


class Online:
    def __init__(self, **status):
        self.status = status

    def request(self, op):
        assert op == "status"
        return self.status


def test_status_pins_file_and_bridge_not_just_root(tmp_path):
    model = saved_model(tmp_path)
    target = Target.for_model(model)
    copied = tmp_path / "copied.spp"
    copied.write_bytes(model.read_bytes())
    digest = hashlib.sha3_256(f"{model.resolve()}\nbridge".encode()).hexdigest()
    live = Online(ok=True, rootUuid="root", bridgeUuid="bridge", modelId=digest)
    assert target.status(live) == live.status
    assert Target.for_model(copied).status(live)["error"] == "model_mismatch"
    assert target.status(Online(ok=True, rootUuid="root"))["error"] == "identity_unavailable"
    assert Target(tmp_path, model_id="0" * 64).status(live)["error"] == "model_id_mismatch"
    assert target.status(Online(ok=False, error="unauthorized"))["error"] == "unauthorized"
    live.status["bridgeUuid"] = "other"
    assert target.status(live)["error"] == "model_mismatch"


def test_file_identity_retains_selected_alias_and_rejects_retargeting(tmp_path, monkeypatch):
    actual = tmp_path / "project"
    actual.mkdir()
    real = saved_model(actual)
    alias = tmp_path / "mapped" / real.name
    alias.parent.mkdir()
    alias.hardlink_to(real)
    other = tmp_path / "copy.spp"
    other.write_bytes(real.read_bytes())
    original_resolve = Path.resolve
    destination = real.resolve()

    # Simulate a mapped drive on hosts without a Windows drive mapping.
    def resolve(path, strict=False):
        if path == alias:
            return destination
        return original_resolve(path, strict=strict)

    monkeypatch.setattr(Path, "resolve", resolve)
    selected = Target.for_model(alias)
    args = setup_project.mcp_config(selected, True)["mcpServers"]["plant-simulation"]["args"]
    assert args[1] == str(alias)
    assert selected.key == real.parent / ".agentsocket.key"

    def status_for(name):
        digest = hashlib.sha3_256(f"{name}\nbridge".encode()).hexdigest()
        return Online(ok=True, bridgeUuid="bridge", rootUuid="root", modelId=digest)

    from_alias, from_real = status_for(alias), status_for(destination)
    assert selected.status(from_alias)["ok"]
    assert selected.status(from_real)["ok"]
    assert selected.status(status_for(other))["error"] == "model_mismatch"
    pinned = Target.for_model(alias, model_id=from_alias.status["modelId"])
    assert pinned.status(from_real)["error"] == "model_id_mismatch"

    destination = other.resolve()
    for reply in (from_real, from_alias, status_for(destination)):
        assert selected.status(reply)["error"] == "model_mismatch"
    alias.unlink()
    assert selected.status(from_alias)["error"] == "model_mismatch"


def test_removed_model_fails_status_even_with_original_digest(tmp_path):
    model = saved_model(tmp_path)
    target = Target.for_model(model)
    digest = hashlib.sha3_256(f"{model.resolve()}\nbridge".encode()).hexdigest()
    model.unlink()
    assert target.status(Online(ok=True, bridgeUuid="bridge", modelId=digest))["error"] == "model_mismatch"


def test_component_manifest_and_sync_allowlist(tmp_path):
    directory = ROOT / "components"
    binary = (directory / "AgentSocket.psobj").read_bytes()
    meta = json.loads((directory / "AgentSocket.json").read_bytes())
    assert client.COMPONENT_VERSION == meta["version"]
    assert hashlib.sha256(binary).hexdigest() == meta["sha256"]
    sync = runpy.run_path(str(ROOT / "skills/agentsocket-release/scripts/sync_skills.py"))
    release = tmp_path / f"AgentSocket-v{meta['version']}"
    release.mkdir()
    for name in sync["CLIENTS"]:
        for folder in (tmp_path, release):
            (folder / name).write_text("# tested\n", encoding="utf-8")
    (release / ".agentsocket.key").write_bytes(b"not-for-distribution")
    (release / "local.spp").touch()
    asset = release / "AgentSocket.psobj"
    asset.write_bytes(binary)
    files = sync["component_files"](tmp_path, directory, meta["version"])
    assert {p.name for p in files} == {"AgentSocket.psobj", "AgentSocket.json"}
    assert all(p.read_bytes() == value for p, value in files.items())
    asset.write_bytes(binary + b"1" * 64)
    with pytest.raises(ValueError, match="may contain a key"):
        sync["component_files"](tmp_path, directory, meta["version"])


def test_native_ps16_component_is_separate_and_verified(tmp_path):
    directory = ROOT / "components"
    sync = runpy.run_path(str(ROOT / "skills/agentsocket-release/scripts/sync_skills.py"))
    version = client.COMPONENT_VERSION
    obj = "AgentSocket.psobj"
    release = tmp_path / f"AgentSocket-PS16.0-v{version}"
    release.mkdir()
    original = tmp_path / f"AgentSocket-v{version}"
    original.mkdir()
    (original / obj).write_bytes((directory / obj).read_bytes())
    for name in sync["CLIENTS"]:
        for folder in (tmp_path, release):
            (folder / name).write_text("# client\n", encoding="utf8")
    binary = (directory / "ps16" / obj).read_bytes()
    (release / obj).write_bytes(binary)
    digest = hashlib.sha256(binary).hexdigest()
    manifest = {"component": version, "platform": "16.0.14", "identityMode": "bridgeRegistry",
                "sha256": {obj: digest}}
    entry = release / "manifest.json"
    entry.write_text(json.dumps(manifest), encoding="utf8")
    files = sync["component_files"](tmp_path, directory, version, plant16=True)
    assert set(files) == {directory / "ps16" / name for name in (obj, "AgentSocket.json")}
    assert all(path.read_bytes() == data for path, data in files.items())
    entry.write_text(json.dumps(dict(manifest, platform="2404")), encoding="utf8")
    with pytest.raises(ValueError, match="16.0.14"):
        sync["component_files"](tmp_path, directory, version, plant16=True)
    entry.write_text(json.dumps(manifest), encoding="utf8")
    (release / obj).write_bytes(binary + b"bad")
    with pytest.raises(ValueError, match="digest"):
        sync["component_files"](tmp_path, directory, version, plant16=True)
    (release / obj).write_bytes((original / obj).read_bytes())
    manifest["sha256"][obj] = hashlib.sha256((original / obj).read_bytes()).hexdigest()
    entry.write_text(json.dumps(manifest), encoding="utf8")
    with pytest.raises(ValueError, match="must differ"):
        sync["component_files"](tmp_path, directory, version, plant16=True)

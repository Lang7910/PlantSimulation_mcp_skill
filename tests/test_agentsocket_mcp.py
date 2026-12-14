"""Check the MCP policy against the same release matrix and client used by skills."""

import argparse
import runpy
from pathlib import Path
from unittest.mock import patch

import pytest

from ps_mcp.live import Target, client
from ps_mcp.operations import BASE, READ, WRITE, describe
from ps_mcp.tools.agentsocket import Bridge

GROUPS = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "skills/agentsocket-release/scripts/sync_skills.py")
)["GROUPS"]


def test_all_reviewed_operations_and_only_their_wire_fields_are_available():
    assert set(READ) == {op for _, reads, _ in GROUPS for op in reads.split()}
    assert set(WRITE) == {op for _, _, writes in GROUPS for op in writes.split()}
    assert not READ.keys() & WRITE.keys()
    assert BASE == set((GROUPS[0][1] + " " + GROUPS[0][2]).split())
    with patch.object(argparse.ArgumentParser, "parse_args", lambda parser: parser):
        parser = client.arguments()
    choices = next(a.choices for a in parser._actions if a.dest == "op")
    for op in {*READ, *WRITE}:
        help_info = describe(op)
        fields = {a.dest for a in choices[op]._actions} - {"help", "rootUuid", "all", "file", "out"}
        if op in {"batch", "batchcheck", "rollback"}:
            fields.add("steps")
        if op == "create":
            fields.add("uuid")  # pin the parent even for base create
        assert fields == set(help_info["required"] + help_info["optional"]), op
        assert help_info["requiresExtension"] == (op not in BASE)
        assert describe(op, read_only=True)["ok"] == (op in READ)
    assert not describe("init-key")["ok"]
    assert not describe("execute_simtalk")["ok"]


class FakeSocket:
    def __init__(self):
        self.calls = []
        self.state = {
            "ok": True,
            "protocol": 1,
            "root": ".Models.Model",
            "rootUuid": "root",
            "bridge": ".M.AgentSocket",
            "controllerUuid": "ec",
            "modelId": "file",
            "extensions": sorted((READ.keys() | WRITE.keys()) - BASE),
            "canEdit": True,
            "running": False,
            "historyAvailable": True,
            "changesAvailable": True,
        }
        self.timeout_at = ""

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def request(self, op, **params):
        self.calls.append((op, params))
        if self.timeout_at == op:
            raise TimeoutError("test timeout")
        if op == "status":
            return self.state.copy()
        return {"ok": True, "id": params["request_id"]}

    def method_source(self, op, text, **params):
        self.source = text
        return self.request(op, **params)


@pytest.fixture
def live(monkeypatch, tmp_path):
    fake = FakeSocket()
    monkeypatch.setattr(Target, "connect", lambda self: fake)
    return Bridge(Target(tmp_path)), fake


def edit(gateway, op="set", params=None, **overrides):
    values = {"edit": True, "root_uuid": "root", "model_id": "file"}
    values.update(overrides)
    return gateway.call(
        op,
        params if params is not None else {"path": "A", "attr": "Label", "value": "", "uuid": "id"},
        **values,
    )


def test_status_first_and_write_on_same_connection(live):
    gateway, fake = live
    assert edit(gateway)["ok"]
    assert [op for op, _ in fake.calls] == ["status", "set"]
    payload = fake.calls[-1][1]
    assert payload["rootUuid"] == "root" and payload["modelId"] == "file"
    assert payload["value"] == "" and len(payload["request_id"]) == 16


def test_legacy_reads_base_and_refuses_undeclared_extensions(live):
    gateway, fake = live
    fake.state.pop("modelId")
    fake.state["extensions"] = ["liblist"]
    assert gateway.call("list")["ok"]
    assert gateway.call("liblist")["ok"]
    assert gateway.call("members", {"path": "A"})["error"] == "extension_unavailable"
    assert [op for op, _ in fake.calls] == ["status", "list", "status", "liblist", "status"]
    assert "modelId" not in fake.calls[1][1]
    assert fake.calls[1][1]["path"] == "."


@pytest.mark.parametrize(
    "status,overrides,code",
    [
        ({"running": True}, {}, "model_busy"),
        ({"running": None}, {}, "model_busy"),
        ({"canEdit": False}, {}, "read_only"),
        ({"protocol": 2}, {}, "invalid_status"),
        ({}, {"root_uuid": "other"}, "root_uuid_mismatch"),
        ({}, {"model_id": "other"}, "model_id_mismatch"),
        ({}, {"model_id": None}, "model_id_required"),
        ({"ok": False, "error": "unauthorized"}, {}, "unauthorized"),
    ],
)
def test_failed_preflight_never_sends_a_write(live, status, overrides, code):
    gateway, fake = live
    fake.state.update(status)
    assert edit(gateway, **overrides)["error"] == code
    assert [op for op, _ in fake.calls] == ["status"]


@pytest.mark.parametrize(
    "op,params,write",
    [
        ("set", {"path": ".", "uuid": "root", "attr": "Label", "value": "x"}, False),
        ("get", {"path": ".", "attr": "Label"}, True),
        ("list", {"op": "set"}, False),
        ("list", {"id": "x"}, False),
        ("list", {"key_file": "x"}, False),
        ("list", {"modelId": "x"}, False),
        ("inspect", {"rootUuid": "other"}, False),
        ("get", {"request_id": "x"}, False),
        ("methodcheck", {"path": "A", "source": "x"}, False),
        ("methodcheck", {"path": "A", "file": "x"}, False),
        ("methodcheck", {"path": "A", "token": "x", "sha3": "x"}, False),
        ("methodset", {"path": "A", "uuid": "a", "revision": "rev"}, True),
        ("methodset", {"path": "A", "uuid": "a", "revision": "rev", "inherit": True, "frame": ".F"}, True),
        ("simreset", {"uuid": "ec", "confirmReset": 1}, True),
        ("batch", {"match": "d", "steps": [{"op": "set"}]}, True),
        ("batchcheck", {"steps": [{"op": "delete", "uuid": "x"}]}, False),
        ("delete", {"path": "X"}, True),
        ("connect", {"path": "X", "uuid": "x", "to": "Y"}, True),
        ("init-key", {}, False),
        ("execute_simtalk", {}, True),
    ],
)
def test_channel_and_parameter_checks_reject_before_connect(live, op, params, write):
    gateway, fake = live
    result = gateway.call(op, params, edit=write)
    assert result["error"] == "invalid_arguments" and not fake.calls


def test_server_read_only_cannot_be_overridden_by_the_model_menu(live):
    gateway, fake = live
    assert edit(Bridge(gateway.target, read_only=True))["error"] == "read_only"
    assert not fake.calls


def test_only_authorized_pause_can_write_while_running(live):
    gateway, fake = live
    fake.state.update(running=True, canEdit=False, canStop=True)
    assert edit(gateway, "simstop", {"uuid": "wrong"})["error"] == "controller_uuid_mismatch"
    assert edit(gateway, "simstop", {"uuid": "ec"})["ok"]
    fake.state["canStop"] = False
    assert edit(gateway, "simstop", {"uuid": "ec"})["error"] == "cannot_stop"
    assert edit(gateway, "simreset", {"uuid": "ec", "confirmReset": True})["error"] == "model_busy"
    assert [op for op, _ in fake.calls if op != "status"] == ["simstop"]


def test_missing_journals_fail_closed(live):
    gateway, fake = live
    fake.state.update(historyAvailable=False, changesAvailable=False)
    assert gateway.call("errors")["error"] == "history_unavailable"
    assert gateway.call("changes")["error"] == "changes_unavailable"
    assert (
        edit(
            gateway,
            "batch",
            {"match": "d", "steps": [{"op": "set", "uuid": "x", "path": "A", "attr": "Label", "value": "v"}]},
        )["error"]
        == "changes_unavailable"
    )
    assert all(op == "status" for op, _ in fake.calls)


def test_method_passes_only_reviewed_code_to_staging_helper(live):
    gateway, fake = live
    code = "-> integer\nreturn 7"
    assert gateway.call("methodcheck", {"path": "Probe"}, source_text=code)["ok"]
    assert fake.source == code and code not in str(fake.calls)
    assert edit(gateway, "methodset", {"path": "Probe", "uuid": "x", "revision": "old"}, source_text=code)[
        "ok"
    ]
    assert fake.source == code and code not in str(fake.calls)
    assert gateway.call("list", source_text=code)["error"] == "invalid_arguments"


def test_local_failures_are_not_reported_as_possible_writes(live):
    gateway, fake = live
    method = {"path": "Probe", "uuid": "x", "revision": "old"}
    for code in ("abc\x00", "x" * 48001):
        result = edit(gateway, "methodset", method, source_text=code)
        assert result["error"] == "invalid_arguments"
    step = {"op": "set", "path": "X", "attr": "Label", "value": "x", "source": "hidden"}
    assert gateway.call("batchcheck", {"steps": [step]})["error"] == "invalid_arguments"
    assert not fake.calls
    huge = {"path": "X", "uuid": "x", "col": 1, "row": 1, "rows": [["数据" * 2000]]}
    assert edit(gateway, "tablewrite", huge)["error"] == "invalid_arguments"
    assert fake.calls == [("status", {})]


def test_status_cannot_ignore_an_explicit_pin(live):
    gateway, fake = live
    assert gateway.call("status", model_id="other")["error"] == "model_id_mismatch"
    fake.state.pop("rootUuid")
    assert gateway.call("status")["error"] == "invalid_status"


def test_no_retry_after_timeout_and_preserve_request_id(live):
    gateway, fake = live
    fake.timeout_at = "set"
    result = edit(gateway)
    assert result["error"] == "write_unconfirmed"
    assert result["requestId"] == fake.calls[-1][1]["request_id"]
    assert [op for op, _ in fake.calls] == ["status", "set"]
    fake.timeout_at = "status"
    assert edit(gateway)["error"] == "connection_failed"
    assert [op for op, _ in fake.calls] == ["status", "set", "status"]

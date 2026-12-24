import asyncio
import subprocess
import sys

import pytest

from ps_mcp import server as server_module
from ps_mcp.live import client


def test_main_runs_stdio_transport_and_logs_to_stderr(monkeypatch, capsys):
    calls = []

    class FakeServer:
        def run(self, transport: str):
            calls.append(transport)

    monkeypatch.setattr(server_module, "create_server", lambda **kw: FakeServer())
    assert server_module.main([]) == 0
    captured = capsys.readouterr()
    assert calls == ["stdio"]
    assert captured.out == ""
    assert "Plant Simulation MCP Server" in captured.err
    assert "AgentSocket" in captured.err


def test_main_handles_keyboard_interrupt_without_traceback(monkeypatch, capsys):
    class InterruptingServer:
        def run(self, transport: str):
            raise KeyboardInterrupt

    monkeypatch.setattr(server_module, "create_server", lambda **kw: InterruptingServer())
    server_module.main([])
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Interrupted; shutting down." in captured.err


def test_doctor_checks_key_without_connecting_or_starting_stdio(monkeypatch, capsys, tmp_path):
    def forbidden(*a, **kw):
        pytest.fail("unexpected transport or live connection")

    monkeypatch.setattr(server_module, "create_server", forbidden)
    monkeypatch.setattr(server_module.Target, "connect", forbidden)
    argv = ["doctor", "--model-dir", str(tmp_path)]
    assert server_module.main(argv) == 1
    client.init_key(tmp_path / ".agentsocket.key")
    assert server_module.main(argv) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "Plant Simulation MCP Doctor" in captured.out
    assert "Python:" in captured.out and "AgentSocket client:" in captured.out
    assert "Key: ready" in captured.out
    assert "PLANTSIM_DOCS_DIR:" not in captured.out
    assert (tmp_path / ".agentsocket.key").read_text() not in captured.out


def test_probe_is_explicit_and_only_calls_status(tmp_path, monkeypatch, capsys):
    client.init_key(tmp_path / ".agentsocket.key")
    calls = []

    def call(bridge, op):
        calls.append(op)
        return {"ok": False, "error": "model_mismatch"}

    monkeypatch.setattr(server_module.agentsocket.Bridge, "call", call)
    assert server_module.main(["doctor", "--probe", "--model-dir", str(tmp_path)]) == 1
    assert calls == ["status"]
    assert "model_mismatch" in capsys.readouterr().out


def test_server_exposes_only_agentsocket_tools_with_informative_annotations():
    def tools(**kwargs):
        return {tool.name: tool for tool in asyncio.run(server_module.create_server(**kwargs).list_tools())}

    default = tools()
    assert set(default) == {"ps_status", "ps_help", "ps_query", "ps_edit"}
    assert default["ps_query"].annotations.readOnlyHint
    assert not default["ps_edit"].annotations.readOnlyHint
    assert default["ps_edit"].annotations.destructiveHint
    assert set(tools(read_only=True)) == set(default) - {"ps_edit"}


def test_server_needs_no_com_modules():
    script = """
import sys
from ps_mcp.server import create_server
create_server()
assert not any(name.split('.')[0] in ('win32com', 'pythoncom') for name in sys.modules)
"""
    subprocess.run([sys.executable, "-B", "-c", script], check=True, timeout=30)


@pytest.mark.parametrize(
    "argv",
    [
        ["--backend", "com"],
        ["--model-dir", ".", "--model", "demo.spp"],
        ["--port", "0"],
        ["--timeout", "inf"],
        ["--host", "192.0.2.1"],
        ["--probe"],
    ],
)
def test_ambiguous_or_invalid_server_config_fails_before_startup(argv):
    with pytest.raises(SystemExit) as error:
        server_module.main(argv)
    assert error.value.code == 2

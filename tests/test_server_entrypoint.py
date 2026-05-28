from ps_mcp import server as server_module


def test_main_runs_stdio_transport_and_logs_to_stderr(monkeypatch, capsys):
    calls = []

    class FakeServer:
        def run(self, transport: str):
            calls.append(transport)

    monkeypatch.setattr(server_module, "server", FakeServer())

    server_module.main()

    captured = capsys.readouterr()
    assert calls == ["stdio"]
    assert captured.out == ""
    assert "Plant Simulation MCP Server" in captured.err


def test_main_handles_keyboard_interrupt_without_traceback(monkeypatch, capsys):
    class InterruptingServer:
        def run(self, transport: str):
            raise KeyboardInterrupt

    monkeypatch.setattr(server_module, "server", InterruptingServer())

    server_module.main()

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Interrupted; shutting down." in captured.err


def test_doctor_prints_environment_report_without_starting_stdio(monkeypatch, capsys):
    calls = []

    class FakeServer:
        def run(self, transport: str):
            calls.append(transport)

    monkeypatch.setattr(server_module, "server", FakeServer())
    monkeypatch.setattr(server_module.sys, "argv", ["ps-mcp", "doctor"])

    server_module.main()

    captured = capsys.readouterr()
    assert calls == []
    assert captured.err == ""
    assert "Plant Simulation MCP Doctor" in captured.out
    assert "Python:" in captured.out
    assert "pywin32:" in captured.out
    assert "PLANTSIM_DOCS_DIR:" not in captured.out


def test_public_mcp_does_not_register_private_docs_tools():
    assert "docs" not in server_module.TOOL_MODULE_NAMES

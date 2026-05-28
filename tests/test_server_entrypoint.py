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

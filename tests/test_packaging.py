import json
from pathlib import Path

try:
    import tomllib
except ImportError:
    import tomli as tomllib


ROOT = Path(__file__).resolve().parents[1]


def test_pyproject_defines_ps_mcp_console_script_without_com_dependencies():
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = data["project"]
    assert project["name"] == "plant-simulation-mcp"
    assert project["scripts"]["ps-mcp"] == "ps_mcp.server:main"
    extras = project["optional-dependencies"]
    assert set(extras) == {"dev"}
    assert all("pywin32" not in dep for dep in project["dependencies"] + extras["dev"])
    mapping = data["tool"]["setuptools"]["package-dir"]
    assert mapping["ps_mcp._client"] == "skills/agentsocket-inspect/scripts"
    assert (ROOT / mapping["ps_mcp._client"] / "agent_socket.py").is_file()


def test_example_mcp_config_selects_a_local_saved_model():
    config_path = ROOT / "mcp_config.example.json"
    assert not (ROOT / "mcp_config.exmple.json").exists()
    config = json.loads(config_path.read_text(encoding="utf-8"))
    server = config["mcpServers"]["plant-simulation"]
    assert server["command"] == "ps-mcp"
    assert server["args"][0] == "--model"
    assert server["args"][1].endswith(".spp")
    assert len(server["args"]) == 2 and "env" not in server

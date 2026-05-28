import json
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_pyproject_defines_ps_mcp_console_script():
    pyproject = ROOT / "pyproject.toml"

    assert pyproject.exists()
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))

    assert data["project"]["name"] == "plant-simulation-mcp"
    assert data["project"]["scripts"]["ps-mcp"] == "ps_mcp.server:main"


def test_example_mcp_config_uses_git_uvx_entrypoint():
    config_path = ROOT / "mcp_config.example.json"

    assert config_path.exists()
    assert not (ROOT / "mcp_config.exmple.json").exists()

    config = json.loads(config_path.read_text(encoding="utf-8"))
    server = config["mcpServers"]["plant-simulation"]

    assert server["command"] == "uvx"
    assert server["args"] == [
        "--from",
        "git+https://github.com/Lang7910/PlantSimulation_mcp_skill",
        "ps-mcp",
    ]
    assert "env" not in server

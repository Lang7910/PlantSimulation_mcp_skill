# Plant Simulation MCP Skill

Python MCP server and installable agent skills for Siemens Plant Simulation logistics modeling workflows.

This repository is intended to be reusable infrastructure. Large project assets such as `Bodyside/`, `test/`, `.spp` models, DWG files, generated outputs, and local Plant Simulation documentation stay outside Git.

## Install the MCP Server

Use the short CLI command `ps-mcp` from a GitHub install:

```json
{
  "mcpServers": {
    "plant-simulation": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/Lang7910/PlantSimulation_mcp_skill",
        "ps-mcp"
      ]
    }
  }
}
```

For local development:

```powershell
python -m pip install -e .
ps-mcp
```

The legacy local entry point also works:

```powershell
python run_server.py
```

## Local Plant Simulation Docs

The MCP includes documentation search tools, but the Plant Simulation Markdown docs are too large to commit. Set `PLANTSIM_DOCS_DIR` to the local docs root when you want those tools:

```powershell
$env:PLANTSIM_DOCS_DIR = "D:/path/to/local/plant-simulation-docs"
ps-mcp
```

Expected layout:

```text
%PLANTSIM_DOCS_DIR%/
  plant-simulation-docs-16-plantsimulationenu/
    markdown/
  plant-simulation-docs-24-vsmlibenu/
    markdown/
```

If `PLANTSIM_DOCS_DIR` is not set, the server falls back to `docs/` in this repository.

## Install Skills in Codex

Install a single skill from GitHub with `/skill-installer`:

```text
/skill-installer install https://github.com/Lang7910/PlantSimulation_mcp_skill/tree/main/skills/flowsimulation-core
```

Current skills:

- `flowsimulation-core`: core skill skeleton for future Plant Simulation logistics modeling workflows.
- `logistics-process-modeling`: process-flow abstraction and simulation modeling guidance.
- `ta-workbook-filler`: workbook filling and audit workflows for TA/capacity inputs.
- `critical-logic-review`: critical review of modeling logic, assumptions, and results.

## Project Assets

Open Codex, Claude Code, or another agent in your logistics project directory. The MCP tools can use explicit model paths supplied by the agent or user; no required project environment variable is needed.

Use `templates/project/` as a lightweight starting point for organizing local model work.

## Development Checks

```powershell
python -m pip install -e .
pytest -q
python -m compileall -q ps_mcp run_server.py
```

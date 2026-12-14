# Plant Simulation MCP Skill

[新项目快速接入 AgentSocket](QUICKSTART.md) · [导入 v2.0 类库](components/AgentSocket.psobj) · [命令对照](skills/agentsocket-inspect/references/capabilities.md)

在已打开的模型里协作，先导入通用类库并放置实例，用 `py setup_project.py "工作模型.spp"` 初始化，再由用户启用实例 Socket，加 `--check` 校验。直接调用随附 Python 客户端无需安装 MCP。

Python MCP server and installable agent skills for Siemens Plant Simulation logistics modeling workflows.

This repository is intended to be reusable infrastructure. Large project assets such as `Bodyside/`, `test/`, `.spp` models, DWG files, and generated outputs stay outside Git.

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

`ps-mcp` is a stdio MCP server command. Configure it in an MCP client; do not use the running server as an interactive terminal prompt.

Run local diagnostics without starting stdio transport:

```powershell
ps-mcp doctor
```

The legacy local entry point also works:

```powershell
python run_server.py
```

## Install Skills in Codex

Install a single skill from GitHub with `/skill-installer`:

```text
/skill-installer install https://github.com/Lang7910/PlantSimulation_mcp_skill/tree/main/skills/flowsimulation-core
```

Current skills:

- `flowsimulation-core`: entry skill; collaboration rules (read-only `.psfm` snapshots, paste-ready changes), project files, session routine, and routing to the other skills.
- `model-change-management`: spec cards before code, change classes A/B, change log and debt ledger, handoff; keeps model code from degrading into patch-on-patch.
- `simtalk-engineering`: SimTalk language limits, structural rules, paste-ready patterns, and a read-only code health check script for `.psfm` snapshots.
- `logistics-process-modeling`: process-flow abstraction and simulation modeling guidance.
- `ta-workbook-filler`: workbook filling and audit workflows for TA/capacity inputs.
- `critical-logic-review`: critical review of modeling logic, assumptions, and results.

### AgentSocket skills

These skills use the local AgentSocket component in a Plant Simulation model. The Python client needs only Python 3.10+ and the project's local key file. The user controls the instance Socket, editing mode and save. Check live capabilities with `status` before choosing a command.

| Skill | Use |
| --- | --- |
| [agentsocket-inspect](skills/agentsocket-inspect/SKILL.md) | Connect, inspect values and inheritance, export a member table. Includes the client, exporter and read-only watcher. |
| [agentsocket-modeling](skills/agentsocket-modeling/SKILL.md) | Edit model instances, connections, custom members and table cells. |
| [agentsocket-library](skills/agentsocket-library/SKILL.md) | Build managed library classes and place their instances. |
| [agentsocket-diagnostics](skills/agentsocket-diagnostics/SKILL.md) | Correlate request errors with readbacks, Windows dialog hints and optional console log evidence. |
| [agentsocket-release](skills/agentsocket-release/SKILL.md) | Check and synchronize skills with a local AgentSocket source tree. |

For release checks, run `py skills/agentsocket-release/scripts/sync_skills.py --source "$source" --check` from the repository root with `$source` set to the component project directory. See the [command matrix](skills/agentsocket-inspect/references/capabilities.md) for version coverage.

## Project Assets

Open Codex, Claude Code, or another agent in your logistics project directory. The MCP tools can use explicit model paths supplied by the agent or user; no required project environment variable is needed.

Use `templates/project/` as a starting point for organizing local model work: `AGENTS.template.md`, and `notes/` templates for open questions, spec cards, change log, and handoff.

## Development Checks

```powershell
python -m pip install -e ".[dev]"
python -m pytest -q
python -m compileall -q ps_mcp run_server.py
ps-mcp doctor
```

## Disclaimer

This project is not an official Siemens Plant Simulation product and is not affiliated with or endorsed by Siemens. It is a third-party project created by Lang: https://x.com/Lang0197.

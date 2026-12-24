# Repository Guidelines

## Project Structure & Module Organization

This repository supports the user's open Siemens Plant Simulation model through AgentSocket, with an optional Python MCP adapter. Models the agent opens itself are handled by the `plantsim-com` skill, outside the MCP server.

- `components/AgentSocket.psobj` is the generic importable class folder. `setup_project.py` initializes a missing model-directory credential or verifies an explicitly selected v2 file.
- `skills/agentsocket-inspect/scripts/` supplies the standard-library clients and the same code packaged for MCP.
- `run_server.py` is the stdio entry point used by MCP clients.
- `ps_mcp/server.py` creates the `FastMCP` server and registers tool modules.
- `ps_mcp/live.py`, `ps_mcp/operations.py` and `ps_mcp/tools/agentsocket.py` handle the verified model target, reviewed operation parameters and per-call permissions.
- `skills/plantsim-com/scripts/plantsim_session.py` keeps a private Plant Simulation process connected through COM for step-by-step building. The MCP server has no COM backend. Never fall back to COM when AgentSocket fails.
- `skills/` stores local Codex/agent skill guides related to logistics simulation.
- `mcp_config.example.json` shows client configuration.
- `templates/project/` documents the recommended local project layout.

## Build, Test, and Development Commands

- `python -m pip install -e .` installs the MCP package for local development.
- `ps-mcp` starts the MCP server after installation; it is not an interactive terminal prompt.
- `ps-mcp doctor --model "model.spp"` checks the local setup. Adding `--probe` queries status without starting stdio transport.
- Run the AgentSocket release skill checks when changing the protocol, packaged client or class folder. Keep live credentials and project assets out of distributions.
- `python run_server.py` starts the same server through the compatibility entry point.
- `pytest -q` runs the test suite.
- `python -m compileall -q ps_mcp run_server.py setup_project.py` checks Python syntax.

## Coding Style & Naming Conventions

- Keep MCP stdout reserved for JSON-RPC messages; write human logs to stderr.
- Keep public MCP behavior generic and installable; project-specific assets or private reference docs belong in local workspaces or skills, not default server config.
- Prefer narrow tool modules under `ps_mcp/tools/`.
- Keep skill folders lowercase and hyphenated, with a required `SKILL.md`.
- Treat `skills/flowsimulation-core/` as the entry skill: shared collaboration rules and routing to other skills.
- Keep skills generic across domains (body shop, paint shop, final assembly, AGV/AMR, AS/RS, EMS, warehouses); put domain detail in `references/` files and project facts in project workspaces.
- Every file path a `SKILL.md` mentions under `references/` or `scripts/` must exist (checked by `tests/test_skill_references.py`).

## Testing Guidelines

For new logic, prefer narrow unit tests for parsing/helpers and a fake COM object for the session script. Avoid tests that require a live Plant Simulation install unless marked as integration tests. Name tests `test_<module>.py` and test functions `test_<behavior>()`. At minimum, run `py_compile` before submitting changes.

## Commit & Pull Request Guidelines

- Keep local Plant Simulation models, drawings, generated docs, and large input workbooks out of commits unless explicitly requested.
- Mention MCP startup and skill validation checks in PRs when changing packaging or skill layout.

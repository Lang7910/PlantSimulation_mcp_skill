# Repository Guidelines

## Project Structure & Module Organization

This repository contains a Python MCP server for Siemens Plant Simulation.

- `run_server.py` is the stdio entry point used by MCP clients.
- `ps_mcp/server.py` creates the `FastMCP` server and registers tool modules.
- `ps_mcp/controller.py` manages the Plant Simulation COM connection.
- `skills/` stores local Codex/agent skill guides related to logistics simulation.
- `mcp_config.example.json` shows client configuration.
- `templates/project/` documents the recommended local project layout.

## Build, Test, and Development Commands

- `python -m pip install -e .` installs the MCP package for local development.
- `ps-mcp` starts the MCP server after installation; it is not an interactive terminal prompt.
- `ps-mcp doctor` checks local environment diagnostics without starting stdio transport.
- `python run_server.py` starts the same server through the compatibility entry point.
- `pytest -q` runs the test suite.
- `python -m compileall -q ps_mcp run_server.py` checks Python syntax.

## Coding Style & Naming Conventions

- Keep MCP stdout reserved for JSON-RPC messages; write human logs to stderr.
- Keep public MCP behavior generic and installable; project-specific assets or private reference docs belong in local workspaces or skills, not default server config.
- Prefer narrow tool modules under `ps_mcp/tools/`.
- Keep skill folders lowercase and hyphenated, with a required `SKILL.md`.
- Treat `skills/flowsimulation-core/` as the entry skill: shared collaboration rules and routing to other skills.
- Keep skills generic across domains (body shop, paint shop, final assembly, AGV/AMR, AS/RS, EMS, warehouses); put domain detail in `references/` files and project facts in project workspaces.
- Every file path a `SKILL.md` mentions under `references/` or `scripts/` must exist (checked by `tests/test_skill_references.py`).

## Testing Guidelines

For new logic, prefer narrow unit tests for parsing/helpers and lightweight mocked controller tests for COM-facing tools. Avoid tests that require a live Plant Simulation install unless marked as integration tests. Name tests `test_<module>.py` and test functions `test_<behavior>()`. At minimum, run `py_compile` before submitting changes.

## Commit & Pull Request Guidelines

- Keep local Plant Simulation models, drawings, generated docs, and large input workbooks out of commits unless explicitly requested.
- Mention MCP startup and skill validation checks in PRs when changing packaging or skill layout.

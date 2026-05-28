---
name: flowsimulation-core
description: Core Plant Simulation logistics modeling skill skeleton. Use when Codex needs shared project conventions, modeling assumptions, MCP tool usage patterns, or future reusable workflow guidance for Plant Simulation logistics simulation work.
---

# Flow Simulation Core

Use this as the shared core skill for Plant Simulation logistics modeling work in this repository.

## Current Scope

- Prefer explicit project and model paths discovered from the active agent workspace.
- Use the Plant Simulation MCP tools for model connection, object inspection, SimTalk execution, tables, simulation control, and local documentation search.
- Keep project evidence such as `.spp` files, drawings, process documents, and generated outputs outside this repository unless the user explicitly asks to version them.
- Load specialized skills such as `logistics-process-modeling` or `ta-workbook-filler` when the task is about process abstraction, cycle-time workbooks, availability inputs, or capacity checks.

## Future Expansion

This skill is intentionally a small installable core. Add stable shared conventions here as the logistics simulation workflow matures, and put detailed domain procedures into dedicated skills or `references/` files.

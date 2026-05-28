# Plant Simulation Project Template

Use this layout for local logistics simulation projects that are driven by the MCP server and agent skills.

```text
project/
  inputs/
    workbooks/
    drawings/
    process-docs/
  models/
    *.spp
  outputs/
  notes/
  project_config.yaml
```

- Keep `.spp` model files, drawings, generated reports, and bulky source documents in the project workspace, not in the MCP package repository.
- Open Codex, Claude Code, or another agent in the project root so it can inspect nearby inputs and pass explicit paths to MCP tools.
- Use `project_config.yaml` for human-readable project metadata; MCP tools should still accept explicit paths from the agent when possible.

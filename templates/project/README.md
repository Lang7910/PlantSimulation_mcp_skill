# Plant Simulation Project Template

Use this layout for local logistics simulation projects worked on with agents (Claude Code, Codex, or others) and the skills in this repository.

```text
project/
  AGENTS.md                 # project facts and rules for agents (copy from AGENTS.template.md)
  inputs/
    workbooks/
    drawings/
    process-docs/
  models/
    *.spp                   # working model, edited only in Plant Simulation
    *.psfm/                 # saved text snapshots for agents to read (read-only for agents)
  outputs/
  notes/
    open-questions.md       # numbered questions for customer / user
    changelog.md            # change log + technical-debt ledger
    handoff.md              # current state for the next session
    specs/
      spec-card.md          # template; one card per decision point
  project_config.yaml
```

- Keep `.spp` model files, `.psfm` snapshots, drawings, generated reports, and bulky source documents in the project workspace, not in the MCP/skill repository.
- The model has one writer: the user's Plant Simulation window. Agents read `.psfm` snapshots and deliver changes as paste-ready code in chat.
- Open the agent in the project root so it can read `AGENTS.md`, `notes/`, inputs, and the latest snapshot.
- Write project notes in the project's working language.
- Use `project_config.yaml` for human-readable project metadata; tools should still accept explicit paths.

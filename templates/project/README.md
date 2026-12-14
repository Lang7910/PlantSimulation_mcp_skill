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
    *.spp                   # working model, saved in Plant Simulation
    .agentsocket.key        # local only, generated once for this directory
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
- For an open model, follow the [AgentSocket quick start](../../QUICKSTART.md). Place one instance in the intended Frame, initialize the key, and have the user enable its Socket. Reference the shared scripts or configure the optional MCP server for the saved model. Skills are installed once per agent environment.
- Record the selected working model, port, collaboration mode and root in `AGENTS.md`. Copy the [ignore rules](.gitignore) into a new project or merge them with existing rules.
- Use the live bridge to read and verify explicitly authorized changes. The user controls permission and saving. For offline projects, review a read-only snapshot and supply paste-ready changes.
- Open the agent in the project root so it can read `AGENTS.md`, `notes/`, inputs, and the latest snapshot.
- Write project notes in the project's working language.
- Use `project_config.yaml` for human-readable project metadata; tools should still accept explicit paths.

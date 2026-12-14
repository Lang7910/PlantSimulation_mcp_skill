# <Project name> simulation

Copy to the project root as `AGENTS.md` and fill in. Keep it to facts and rules that every session needs; put plans in `notes/`.

## Goal

- Study question: <what the simulation must answer, e.g. can the line reach 30 JPH net>
- Domain: <body shop / paint shop / final assembly / AGV / AS/RS / EMS / warehouse / mixed>
- Reference model (if any): <path, what to take from it>

## Model and snapshots

- Plant Simulation version used by the user: <e.g. 16.04 or 2404>
- Working model at <path to .spp>, saved by the user in Plant Simulation.
- Collaboration mode is <AgentSocket / manual snapshot review>. For live access, use port <30012>, the local key beside the model and the verified root <.Models.Model>. Keep credentials out of notes and version control.
- Use <shared Python client path or AgentSocket MCP entry>. Review the live status again after a Save As or a change of file location.
- Snapshot for agents: <path pattern of .psfm>, latest: <name, date>. Read-only. If several copies exist, the one the user names wins.
- Run root frame: <e.g. .Models.Model>
- Where project code lives: <frames/classes holding the project's own SimTalk>
- Shared helpers: <object path>; call from classes as <reference attribute>.method(...)

## Inputs

| Topic | File | Notes |
|---|---|---|
| Layout | <path> | <floors / areas> |
| Process list / cycle times | <path> | |
| Equipment list / TA | <path> | <columns used for equipment IDs> |
| Ratios and rules | <path or "user, see open-questions"> | |

## Naming

- Object naming rule: <e.g. _<area><type><number>, `_12TC205`>
- Variant / carrier names: <...>

## Rules

- First check `ps_status` or the shared client's `status`. Verify root, rootUuid, bridge, modelId if available, mode, canEdit, running and extensions. Use AgentSocket only for authorized changes. Check current values and UUIDs first and read back afterwards. Verify uncertain results before continuing.
- Leave menu, Socket and saving to the user. Start, stop or reset the simulation only with specific authorization. Never launch a separate COM session as a fallback.
- Snapshots are read-only. When an operation is unavailable, provide the exact manual change, change class (A/B) and verification steps.
- SimTalk: follow `simtalk-engineering`; keep array literals and parameter lists on one line; do not invent functions not present in <version>.
- Before new routing or control logic, write a spec card in `notes/specs/` (`model-change-management`).
- Random streams: <stream number per decision point, or "single helper <name>">
- Baseline for Class B comparisons: <random variant, run length, statistics to compare>

## Project-specific mechanisms

<Short facts that took effort to find: how a storage system hands over carriers, which class is a copy of which, known traps. Link to longer notes instead of pasting them here.>

# <Project name> simulation

Copy to the project root as `AGENTS.md` and fill in. Keep it to facts and rules that every session needs; put plans in `notes/`.

## Goal

- Study question: <what the simulation must answer, e.g. can the line reach 30 JPH net>
- Domain: <body shop / paint shop / final assembly / AGV / AS/RS / EMS / warehouse / mixed>
- Reference model (if any): <path, what to take from it>

## Model and snapshots

- Plant Simulation version used by the user: <e.g. 16.04 or 2404>
- Working model: <path to .spp>; edited only by the user.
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

- Agents do not edit snapshots or the working model. Deliver: object path, location, paste-ready code, change class (A/B), verification.
- SimTalk: follow `simtalk-engineering`; keep array literals and parameter lists on one line; do not invent functions not present in <version>.
- Before new routing or control logic, write a spec card in `notes/specs/` (`model-change-management`).
- Random streams: <stream number per decision point, or "single helper <name>">
- Baseline for Class B comparisons: <random variant, run length, statistics to compare>

## Project-specific mechanisms

<Short facts that took effort to find: how a storage system hands over carriers, which class is a copy of which, known traps. Link to longer notes instead of pasting them here.>

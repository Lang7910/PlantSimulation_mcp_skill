---
name: flowsimulation-core
description: Entry skill for Siemens Plant Simulation logistics and manufacturing simulation work (body shop, paint shop, final assembly, AGV/AMR, AS/RS, EMS, conveyors, warehouses). Use at the start of any Plant Simulation project task, when connecting to an open model via AgentSocket or its MCP tools, reading a saved .psfm snapshot, working on an independent .spp copy via Python COM, writing or reviewing SimTalk for a model, planning a model change, or handing a project over between sessions. Sets the collaboration rules and routes to the specialised skills.
---

# Flow Simulation Core

Shared rules for agent work on Plant Simulation projects. Read this first, then load the specialised skill the task needs.

## Skill Routing

Read the project's access rules before making any live request, including `status`. For a snapshot-only project, stay within the permitted saved inputs. A loaded bridge and an installed skill never grant access on their own.

The full installation contains this entry skill and the eleven specialists below. With a smaller installation, use an available repository copy of a missing guide or report which guide is missing. Select only the skills relevant to the task. `agentsocket-release` is for maintainers.

| Task | Load |
|---|---|
| Any change to model logic or SimTalk: new routing, new control, bug fix, cleanup | `model-change-management` first, then `simtalk-engineering` |
| Writing, reviewing, or refactoring SimTalk; running a code health check | `simtalk-engineering` |
| Input-data audit, process flow, station granularity, naming, object abstraction | `logistics-process-modeling` |
| TA/availability, cycle-time, safety-zone, input or theoretical-capacity workbooks | `ta-workbook-filler` |
| "Can it be modeled this way", "why did this result happen", experiment comparison | `critical-logic-review` |
| Build a new model, change a saved copy in a window the user can watch, export an older SPP to PSFM or run paired experiments | `plantsim-com` |
| Set up an AgentSocket project, connect to a window the user opened, inspect live values, members or inheritance | `agentsocket-inspect` |
| Create, edit, connect or delete live instances, check or update Method source and bind controls via AgentSocket | `agentsocket-modeling` |
| Create managed library classes, edit a Frame class or instantiate it | `agentsocket-library` |
| AgentSocket errors, ambiguous writes, simulation faults or possible dialogs | `agentsocket-diagnostics` |
| Release AgentSocket or synchronize its skills and clients | `agentsocket-release` |

Several can apply at once. A request such as "add a repair loop" is a model change (`model-change-management`), will produce SimTalk (`simtalk-engineering`), and may need flow abstraction (`logistics-process-modeling`).

## Collaboration Model

The user's Plant Simulation session owns the working model. Choose the connection by who opened the window. To build a new model, or to change one that can be saved first, prefer `plantsim-com`. It opens a copy in a visible window that the user can watch and edit. Use AgentSocket for a window the user opened themselves when its unsaved state matters. Use the bundled Python client or the AgentSocket MCP tools. Both communicate with the same instance through the same local socket. Skills explain the workflow and are optional for direct Python use.

- For a live session, start with `ps_status` or the appropriate client's `status` command. For a new project follow `agentsocket-inspect`. A project can point to a shared installation. Only the model and its local credential need to live in the model folder.
- Check the root path, root UUID, bridge, current mode, running state and advertised extensions. For v2 also check the file identity. When using MCP, select the saved model with `--model`. Use `ps_help` for the parameter names and `ps_query` for reads. Supply `root_uuid` and the available `model_id` to `ps_edit` for authorized changes. Consult the matching skill before writing.
- Read the current value and target UUID. Recheck the object after writing. Report changes in memory separately from the last saved version. The user controls the menu, the Socket and saving. Start, pause or reset a simulation only with specific authorization. An uncertain response calls for verification before further writes.
- For work on saved copies, `plantsim-com` covers both the shared window and unattended Python runs. Results stay in new files until the user adopts them. The legacy COM MCP backend remains available for clients that explicitly request it. Never switch to COM to work around a missing extension, failed connection or read-only menu.
- Saved snapshots (`.psfm`, one text/YAML file per object) are **read-only** for the agent. If the agent edits a snapshot, the user's next save overwrites it, or the user must reopen the model to see it. Neither is acceptable.
- When the project permits live Method work, first use `methodinfo` to capture current source and revision. Where available, check the candidate with `methodcheck` before an authorized edit. Follow `simtalk-engineering` and `agentsocket-modeling` for exact preconditions, readback and independent behavioral verification.
- For manual edits and unsupported operations, deliver the object path, exact insertion or replacement point, paste-ready code, change class (see `model-change-management`) and verification steps. The user applies, compiles, runs and saves. Check the next saved snapshot when available.
- For older models (for example 16.x `.spp`), use a supplied `.psfm` or export a copy using `plantsim-com` with a compatible newer version. Preserve the original, identify the source revision and record the export version. Cross-version snapshots may be stale and simulation results may differ.
- Distinguish live responses from saved data. Report a failed connection before using any snapshot as historical evidence.
- Follow the project `AGENTS.md`; project rules override this skill.

## Reading a `.psfm` Snapshot

- Every object is a YAML file; frames and classes are directories. Method code is in a `Program: |` block scalar.
- Instances under `Models/` often contain only `Origin` (a UUID). Follow `Origin` to the class in `ApplicationObjects/` or a frame template to find the actual `Program` or user-defined attributes. Report which level actually holds the code.
- Distinguish component inheritance from a project's own `ObjectType` attribute; a copied class may still report the original type.
- A snapshot saved after a run also holds runtime state: table contents, statistics, MU positions, attribute values. Use it as evidence for "what the last run did", and say whether the run was finished, reset, or frozen mid-run.
- Snapshot folders on network or synced drives can be very slow. Copy the needed subtree to a scratch directory before running wide searches.
- State what kind of evidence supports each claim: snapshot read, compiled by the user, short run, full run compared with a baseline, or screenshot.

## Project Files

A project should keep its durable memory in files, not in chat history. Templates live in this repository under `templates/project/`.

| File | Purpose |
|---|---|
| `AGENTS.md` | Project facts and rules: current snapshot, model root, where code lives, inputs, naming, version, read-only rules |
| `notes/open-questions.md` | Numbered questions for the customer or user; never delete, mark answered |
| `notes/specs/*.md` | One spec card per decision point (routing, dispatch, buffer, release rule) |
| `notes/changelog.md` | Change log and technical-debt ledger |
| `notes/handoff.md` | Current state for the next session |
| `notes/refactor-guide.md` | Optional: project-specific cleanup plan with progress checkboxes |

If the project lacks these, propose creating them from the templates the first time they are needed; do not create a full set unasked for a one-off question.

## Session Routine

Start of session:

1. Read `AGENTS.md` and `notes/handoff.md` if present.
2. Confirm the live target for an online task. For saved-file analysis, identify the latest snapshot and compare it with the handoff.
3. Check the debt ledger in `notes/changelog.md` before adding new features.

End of a session that changed or planned model logic:

1. Update `notes/changelog.md` (what, where, class, verification level).
2. Update `notes/handoff.md` (done, pending user action, next step, open risks).
3. Add new facts or rules to `AGENTS.md` only when they will matter again.

## Domain Coverage

Projects differ: body shop, paint shop, final assembly, AGV/AMR fleets, AS/RS and high-bay warehouses, EMS, conveyor networks, warehouses and distribution. Do not assume one domain's objects or rules apply to another.

- Identify the domain mechanisms during the data audit: carriers or skids in a closed loop, transfer cars, lifts, turntables, continuous process sections versus indexed stations, sequencing or color buffers, repair and audit loops, storage and retrieval strategies, vehicle dispatch, charging, traffic control.
- Domain references live in `logistics-process-modeling/references/` (AS/RS, AGV/AMR so far). Read the matching one before modeling that part of a system.
- When a project's mechanism is not covered by any skill, write down the decision as a spec card and confirm it with the user instead of importing assumptions from another domain.

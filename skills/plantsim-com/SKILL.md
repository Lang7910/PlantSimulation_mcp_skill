---
name: plantsim-com
description: Build, edit, run and test Siemens Plant Simulation models from Python through COM on Windows. Use to create a model from scratch, let the user watch it being built in a visible window, change a saved SPP copy, export PSFM from older models, run background experiments, compare Class B changes and export results. Use AgentSocket only for a window the user opened themselves and its unsaved state.
---

# Work on Plant Simulation models through COM

COM starts its own Plant Simulation process. It cannot attach to a window the user opened. `ExecuteSimTalk` runs any SimTalk, so an agent can create objects, connect them, write Methods, fill tables and run the simulation.

## Choose a workflow

| User goal | Workflow |
| --- | --- |
| Build a model, change one step by step, or watch the work | Shared window. Use `scripts/plantsim_session.py` and read [the shared window guide](references/shared-window.md). For more than about 30 objects, also read [the large model guide](references/large-models.md). |
| Export PSFM, run experiments, collect statistics | Background run. Write a task-specific script from [the background examples](references/python-2404.md). |
| Understand saved structure when a current PSFM exists | Search the snapshot read-only using `flowsimulation-core`. |
| Read or change a window the user already has open | Ask the user to save, then work on a copy here. If the unsaved state itself matters, use `agentsocket-inspect`. |

## Rules for both workflows

1. **Pin the version.** Use a versioned ProgID such as `Tecnomatix.PlantSimulation.RemoteControl.24.4`. Without a version, Windows starts the newest registration. A model saved by a newer release may not open in the user's release. Never fall back to another version when a start fails.
2. **Own the process.** Use `DispatchEx`, confirm that its PID is new, and close only that PID. Never close processes by name.
3. **Work on copies.** Record the source path and SHA-256. Save results to a new file and check that the source hash is unchanged. Use trusted models. Before loading, look for external writes, PLCs, databases, automatic Socket startup and relative paths. A copied file does not isolate these. Preserve trust settings.
4. **Make errors visible.** Call `SetStopSimulationOnError(True)` before a run. Without it, 2404 stops at a failing Method while `HasSimulationError()` stays false. `OpenConsoleLogFile` records the Method path and line.
5. **Judge a run by its clock and its output.** Compare `SimTime` with the requested end, together with the error state and the business metrics. A deadlocked model also reaches the end time.
6. **Save before `Quit()`.** `Quit()` discards unsaved changes without asking.

Follow `model-change-management` to scope changes and `simtalk-engineering` for code. A project `AGENTS.md` that forbids COM or live access takes precedence.

## Export a readable snapshot

Open a copy in a compatible version. Call `saveFolderModel` with a fresh destination, then verify `$ModelInfo.yaml`, object YAML and the required object paths. On 2404, `SaveModel` with a `.psfm` suffix can produce a single binary file. Preserve the older SPP, record the export version and treat the snapshot as read-only. A successful conversion does not establish equal simulation results across versions.

## Compare changes that may affect results

Use the Class B workflow in `model-change-management`. Define the baseline, one intended change and the metrics first.

- Start each case from the same saved baseline, or document hashes and differences for two designated versions. Match root Frame, controller, inputs, initial state, warm-up and measurement window. A reset clears work in progress. Omit it when resuming a frozen run.
- Match random-number variants within each pair. Set and read back the variant after reset, and check for initialization overrides. Identical variants may consume random numbers differently when event order changes. Pair several variants when randomness matters and qualify any single-run conclusion.
- List timeouts, early stops, errors and missing results separately. Exclude incomplete cases from means. A verified zero count may be meaningful.
- Deliver CSV and a summary of differences as needed. Include version, scenario, variant, parameters, duration, completion status, metric paths and units. Use project definitions for output, JPH, station statistics and inventory.

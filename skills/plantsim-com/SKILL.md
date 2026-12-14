---
name: plantsim-com
description: Drive a separate Siemens Plant Simulation COM process on Windows using Python and pywin32. Use for saved SPP copies, PSFM exports from older models, background experiments, paired Class B comparisons and results exports. Use AgentSocket for the user's open session and unsaved state.
---

# Work on isolated model copies with Python

## Select the model and workflow

| User goal | Workflow |
| --- | --- |
| Read a recent edit, change the current model or check live inventory | Verify the open model with `agentsocket-inspect` and use `agentsocket-modeling` for authorized changes. |
| Understand saved structure and methods when a current PSFM exists | Search the snapshot read-only using `flowsimulation-core`. |
| Export an older SPP, test changes on a copy, run experiments or collect statistics | Write a task-specific Python script using this skill. |

COM here works on saved files. To include unsaved edits, explain the difference and obtain a saved copy containing them. Never switch to COM to bypass a failed connection, read-only menu or missing permission.

## Run a task

1. Identify the source SPP, required version, deliverables and whether a run is requested. Record path, timestamp and SHA-256. Use trusted models. Check opening and initialization for external writes, PLCs, databases, automatic Socket startup and relative dependencies. Copies alone cannot isolate external effects. Keep credentials local, preserve trust settings and avoid production systems.
2. Use an installed, licensed version and Python with `pywin32`. Confirm the versioned ProgID on multi-version machines. Write only the code needed for this task. This workflow requires no AgentSocket class, MCP service or `ps_mcp` installation. See the [tested 2404 examples](references/python-2404.md).
3. Create a fresh folder and copy per trial. Use `DispatchEx` and verify a new PID before loading or closing anything. Read `modelFile` to verify the working copy. Stop and preserve diagnostics if the version, license or ownership is uncertain. Never close another instance.
4. Export and inspection usually require no reset or run. Save a new model only when requested and reopen it to verify. Use `finally` to quit only the owned process. Recheck the source hash and report changes to the source, failures and unverified steps.

## Export a readable snapshot

Open a copy in a compatible version. Use `saveFolderModel` with a fresh destination. Verify `$ModelInfo.yaml`, object YAML and the required object paths. On 2404, `SaveModel` with a `.psfm` suffix can produce a single binary file. Preserve the older SPP, record the actual export version and treat the snapshot as read-only. A successful conversion cannot establish equal simulation results across versions.

## Compare changes that may affect results

Use the Class B workflow in `model-change-management`. Define the baseline, one intended change and metric definitions first.

- Start each case from the same saved baseline or document hashes and differences for two designated versions. Match root Frame, controller, inputs, initial state, warm-up and measurement window. A reset clears work in progress. Omit the reset example when resuming a frozen run.
- Match random-number variants within each pair. Set and read back the variant after reset. Check for initialization overrides. Identical variants may consume random numbers differently when event order changes. Pair multiple variants when randomness matters and qualify any single-run conclusion.
- Verify running state, errors, final clock and business metrics together. List timeouts, early stops, errors and missing results separately. Exclude incomplete cases from means. A verified zero count may be meaningful.
- Deliver CSV and a summary of differences as needed. Include version, scenario, variant, parameters, duration, completion status, metric paths and units. Use project definitions for output, JPH, station statistics and inventory. Report verified differences and recommendations. Changes to copies stay separate from the working session.

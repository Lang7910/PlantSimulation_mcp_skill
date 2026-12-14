---
name: agentsocket-release
description: Maintain the Siemens Plant Simulation AgentSocket component, Python clients and matching skills. Use when adding commands, changing permissions, reviewing SimTalk coverage, packaging a release or synchronizing client and skill versions.
metadata:
  agentsocket-version: "2.0"
---

# Maintain an AgentSocket release

Keep stable skill names. Coordinate the component source and the skill repository. For skill documentation or sync-tool changes alone, validate the skill repository.

## Component project

- Read the local rules, README, handoff and change log. For live work first run `py agent_socket.py status`. Check `root`, `rootUuid`, `bridge`, `mode`, `canEdit`, `running` and `extensions`. Record deployed capabilities separately from the development version. The user controls the menu, Socket and saving.
- Maintain modules in `simtalk/`. Review routing, permissions and `status.extensions` in ASDispatch together with client arguments, errors and tests. Reads must preserve permissions and avoid executing user methods or sampling distributions. Syntax checks must keep business code unreachable. Test unsupported versions, encryption, staged-file digests and relative binding. For writes cover read-only mode, running state, UUID conflicts, scope violations and readback.
- For component changes, create an empty output directory, run `.\build.ps1 -OutputDirectory $out` and `.\tests\run.ps1 -ModelDirectory $out`. Verify isolation, fresh installation and the three-Method upgrade. Preserve snapshots and older packages. Never distribute local keys.
- Follow the release manifest for legacy single-Method upgrades versus three-Method upgrades from v1.4.1. For the latter, the user disables the instance Socket and updates ASOnError, ASDispatch and AgentSocketCallback on the class. Use the full `ASDispatch-standalone.simtalk` and preserve ASHandle's local error handler. Modular code depends on companion Methods. After installation check `extensions` and `historyAvailable`. New projects may import the released `AgentSocket.psobj`.
- Synchronize the ASDispatch response version, the first `## vX.Y` or `## vX.Y.Z` heading in README, the change log and the handoff. Run `py tests/test_watch_agent.py` and isolated error cases. Distinguish request errors, independent simulation faults and visible dialog evidence.

## Skill repository

From the PlantSimulation_mcp_skill root, set `$source` to the trusted AgentSocket source tree. Use the [sync utility](scripts/sync_skills.py) here. Leave personal installations alone.

1. Start with `py skills/agentsocket-release/scripts/sync_skills.py --source $source --check`. This compares local files without contacting a model. When operations are added, removed or reclassified, review protocol and permissions before updating `GROUPS`. Preserve the first supported release for each operation.
2. Update instructions, parameters, examples and tests. Keep skill prose, references, generated command tables and interface metadata in English. Preserve exact UI literals, object paths and protocol identifiers. `agentsocket-inspect` covers connection and live queries, `agentsocket-modeling` covers edits, `agentsocket-library` covers derivation and instantiation, and `agentsocket-diagnostics` covers failures and recovery. Document only implemented behavior. Check changes in meaning, access or response structure even when names stay the same.
3. Inspect client sources for distributable content. Run `py skills/agentsocket-release/scripts/sync_skills.py --source $source --update` to refresh five version fields, the command table and the seven clients `agent_socket.py`, `browse_members.py`, `watch_agent.py`, `table_io.py`, `run_experiment.py`, `agent_batch.py` and `spp_backup.py`. Handwritten prose is retained. Review the diff and rerun `--check`.
4. Run `py -m pytest -q` and the skill validator. Check parsing of CLI examples and verify responses for changed scenarios, including missing extensions on older releases. Report source version, live capabilities, test results and pending upgrades. A repository update leaves open models and installed skills unchanged.

## Distribute the class folder

The repository ships the importable class folder separately in `components`. Check the release directory and isolated import, then run `py skills/agentsocket-release/scripts/sync_skills.py --source $source --components components --check`. When necessary use `--update`, review the changes and check again. Use only the versioned `AgentSocket.psobj` and its version and digest metadata. Reject stale root-level copies. Inspect the export for project data, keys and run history. Standalone skills omit the class folder.

### Native 16.0 build

Use the separate 16.0.14 profile from the component project. Run its build script with `-Plant16`, an empty output directory and a Python interpreter with pywin32. Use its test runner with `-Plant16` and the new release directory. The 2404 standalone upgrade does not apply. Keep `components/AgentSocket.psobj` for 2404. Check the separate 16.0 export with `--components components --plant16 --check`. After verifying its source, import and manifest, use `--plant16 --update` with the same component directory to sync both builds. Run the native tests with `-SkillRepository` pointing to this checkout to verify the shipped 16.0 folder against all MCP operations. Include the platform and registry behavior in setup and recovery guidance. Never ship the demo model or a key in the skills.

## Test MCP and v2 recovery

Check the operation groups and fields in `ps_mcp/operations.py` and preconditions in `ps_mcp/tools/agentsocket.py`. Verify differences between CLI and MCP arguments, read-only behavior, missing extensions, timeouts and lost receipts. Keep the default server on the selected AgentSocket connection. Check that source and packaged installations load the same reviewed client. Only explicit legacy COM selection should register old tools.

On a Plant Simulation 2404 test host run `tests/integration/run_2404.ps1` as described in README with the matching trusted release. It uses a private process and copy, imports the repository class folder, and checks identity, permissions, command coverage and output after 60 simulated seconds. Add scenarios for new operations to `tests/integration/check_live.py`. Unit tests must remain independent of the user's model.

Test batch permissions, per-step identities, identical values with different inheritance, stale digests, error indexes, delayed observers, disconnects, lost receipts and interrupted rollback. Compare the actual inherited source after a clean install and a three-Method upgrade. Back up a saved model and reopen a separate restoration. Exclude models, credentials, plans, logs and journals from the skills. Check generated references and every bundled script.

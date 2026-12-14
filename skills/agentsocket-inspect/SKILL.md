---
name: agentsocket-inspect
description: Connect to an open Siemens Plant Simulation model through local AgentSocket. Inspect live objects, members, inheritance, method source, controls, work in progress, simulation results and write history, or export a member report. Use flowsimulation-core for a saved PSFM alone.
metadata:
  agentsocket-version: "2.0"
---

# Inspect a live model with AgentSocket

## Set up a project

Check the project's access rules before the first request. Use a saved local working model. Check the installed Plant Simulation version before importing. Use `components/AgentSocket.psobj` for 2404 or `components/ps16/AgentSocket.psobj` for 16.0 (tested on 16.0.14). Try other 16.0 patch levels in an empty model first. Import the matching class folder, place one instance of `.AgentSocket.AgentSocket` in the collaboration root Frame, keep it read-only and save. Check for an existing instance and its version before importing.

When setting up a new project, run `py setup_project.py "Work.spp"` in the repository root to create a missing credential next to the model. The user turns on the instance Socket. Run `py setup_project.py "Work.spp" --check` to verify v2 file identity. Supply the path used to open the file. If only the skill is installed, use the bundled client with `--key-file` and `init-key` for initial creation. Preserve any existing key. See QUICKSTART.md in the repository.

On the native 16.0 build, status reports `platform="16.0"` and `identityMode="bridgeRegistry"`. The instance registers actual object references in its internal `ASIds` table, including on first reads. The menu still blocks business edits in read-only mode. Keep the registry intact. IDs persist with a saved model. Recheck them after reopening, replacing the bridge or using Save As. Use the returned object UUID, even if the native attribute list omits UUID. Treat `skipLongIntervals=null` as unavailable.

## Choose a client

Use the bundled Python client or the AgentSocket MCP adapter for the same instance. Diagnose a failed connection before proceeding. Never switch to a COM copy to work around a failure.

- In MCP, call `ps_status` first. Check model identity and `fileVerified`. A directory-only connection requires independent confirmation of the instance. Use offline `ps_help` with `operation` to inspect parameters. Gate each extension on the live response.
- For `ps_query` use `operation` and `params`. For example, `{"operation":"get","params":{"path":"EventController","attr":"SimTime"}}`. Keep field names such as `frameUuid` and `classUuid`. On v2, pin the previous `model_id` at the top level.
- Pass each page's `next` as the next `offset`. MCP does not accept file paths, credentials, server addresses or `--all`. Use the bundled scripts for exports, continuous monitoring, journaled batches and SPP backups.

## Confirm the target

1. For direct Python access, start with `py agent_socket.py status`. Use a verified local client or the bundled [client](scripts/agent_socket.py) and [member browser](scripts/browse_members.py). Both need only the Python 3.10+ standard library.
2. Check `ok`, `root`, `rootUuid`, `bridge`, `mode`, `canEdit`, `running`, `simTime` and `extensions`. Copies can share UUIDs. Check a distinguishing object if necessary. The user controls the Socket and menu. Leave them unchanged. If access fails, state that live evidence is unavailable and date any snapshot used.
3. Check individual extensions against the [command matrix](references/capabilities.md). Protocol `1`, a client version or a filename alone cannot establish support. Older components may offer only `list`, `inspect` and selected `get` fields. Keep unavailable fields distinct from empty values.

The client connects only to localhost, by default on port 30012. It looks for the key beside the script. Examples assume a local client in the model directory. With a shared installation, set `$client` to its full path and use `py $client --key-file .\.agentsocket.key status` from the model directory. Keep that option before subsequent subcommands. Pass only the path. Never display, copy or distribute the key. Leave the user window and PSFM untouched.

If supported, use `py agent_socket.py health` and `py agent_socket.py errors`. For repeated checks, the [local observer](scripts/watch_agent.py) accepts `--key-file` and `py watch_agent.py --samples 5 --interval 1`. Request history cannot establish the absence of simulation errors. See `agentsocket-diagnostics` for interpreting window and log evidence.

## Query the model

Replace illustrative names with exact model names, preserving case and language. `.` denotes the Frame containing the bridge. Navigate its children and avoid the bridge internals.

| Goal | Commands and checks |
| --- | --- |
| Browse objects and connectors | `py agent_socket.py list . --offset 0`. Continue while `next < total`. Check `from` and `to` on connectors. |
| Inspect an object | `py agent_socket.py inspect StationA`. Read `object.uuid`, `fields`, `state` and `custom`. |
| Read time or inventory | `py agent_socket.py get EventController SimTime` and `py agent_socket.py get StationA NumMU`. |
| Read a cell or ordinary unencrypted Method | `py agent_socket.py cell Limits 1 2` uses one-based column then row. Use `py agent_socket.py get Calculate Program` for basic source access or `py agent_socket.py methodinfo Calculate` for current source and revision if supported. |
| Enumerate members and values | `py agent_socket.py members StationA --all` and `py agent_socket.py getall StationA --all`. Join by name and report member, value and failure counts separately. |
| Filter by kind | `py agent_socket.py attributes StationA --all`, `py agent_socket.py methods StationA --all`, `py agent_socket.py controls StationA --all`, `py agent_socket.py custom StationA --all`. |
| Read selected values | `py agent_socket.py getmany StationA ProcTime EnergyCurrentState EntranceCtrl`. Request 1 to 50 names and check `ok`, `error` and `value` for each. |
| Trace inheritance | `py agent_socket.py inheritance InspectUnit1.Tester ProcTime`. Read `chain`, `source` and `sourceUuid`. |
| Inspect a distribution without sampling | `py agent_socket.py distribution StationA ProcTime`. Omit the attribute to page through distributions. |

- A four-second constant may return `distribution="Const"` and `value="0:04"`. Compare the distribution, unit and equivalent time. Check the parameter text for nonconstant distributions.
- A known member may be unreadable. Read control bindings and Method signatures without evaluating executable members. Check `readable` and distinguish zero, false, empty reference and failure.
- Pin supported queries with `--uuid`. For managed Frame classes, use `--frame .ProcessLib.InspectUnit --frame-uuid $frameId` and class-relative paths. Use `--all` from offset zero or follow `next`. Pages may span different simulation times. Named distribution and inheritance lookups are single requests.
- Check for `members`, `getall` and `inheritance` before running `py browse_members.py StationA --trace --out StationA.html`. Use a fresh file and record the source and time. The report may contain Method source. Keep it within the project.

## Read DataTables

Check `tableinfo` and `tableread`. Run `py agent_socket.py tableinfo Limits --offset 0` for dimensions, column indexes, inheritance and types. Follow `next`. Headers may define width even with zero data rows. Use `py agent_socket.py tableread Limits 1 1 2 5` for two columns and five rows from column 1, row 1. Keep null distinct from zero, false and an empty string. Formula cells can cause rejection. Use `--frame` and `--frame-uuid` for class tables.

Use the [table utility](scripts/table_io.py) with `py table_io.py export Limits --out Limits.json` to preserve scalar types and blanks in a fresh local file. Supply the model key path with `--key-file`. Note any activity during paged reads.

## Query a consistent simulation sample

If available, use `py agent_socket.py simstate` for `controllerUuid`, running and resetting flags, `simTime`, `end`, `variant` and real-time scaling. Use `py agent_socket.py results StationA Outlet` to read 1 to 32 objects in one callback. Pin them with `--target-uuids $id1 $id2`. Read available fields such as `NumMU`, `StatNumIn`, `StatNumOut` and `StatWorkingPortion`. Never substitute zero for missing results. Preview runs with the [experiment utility](scripts/run_experiment.py). Follow `agentsocket-modeling` for authorized execution.

## Verify v2 identity and history

Check `bridgeUuid` and `modelId` in addition to the root. The latter depends on the opened path and bridge UUID. A new Save As path changes it. To pin a v2 file, supply `--model-id $modelId` before the subcommand. First confirm v2 support because older components may ignore unknown parameters. The observer compares available file and controller identities.

Check `changesAvailable` before `py agent_socket.py changes --after 0`. Inspect up to 50 recent accepted write requests by `changeSeq`, request ID and operation. Start at zero, then use the last `latest`. A truncated history or `cursorAhead` prevents a complete reconstruction. User edits in the UI are outside this history. Always read back the target, especially on older or partially upgraded components.

The [batch utility](scripts/agent_batch.py) reviews local journals. The [backup utility](scripts/spp_backup.py) handles saved SPP files only. See `agentsocket-modeling` for edits and `agentsocket-diagnostics` for recovery.

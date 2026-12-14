---
name: agentsocket-modeling
description: Make authorized edits in an open Siemens Plant Simulation model through AgentSocket. Create and connect instances, edit attributes, DataTables and Method source, bind controls, manage custom members, run experiments, review reversible batches and restore backups. Use agentsocket-library for class templates and library instances.
metadata:
  agentsocket-version: "2.0"
---

# Edit a live model with AgentSocket

## Select the client and verify permission

For MCP start with `ps_status`. Check `ps_help` for arguments and `ps_query` for the target. In `ps_edit` supply `operation`, `root_uuid` and the v2 `model_id` at the top level. Put `uuid` and other operation fields inside `params`. For creation supply the parent UUID. For connections supply both endpoint UUIDs. Honor `mcpReadOnly=true`. Read back the object and value after each edit.

- For `methodcheck` and `methodset`, pass reviewed SimTalk as top-level `source_text`. The local client stages it next to the model and checks its digest. The interface does not accept arbitrary file paths, tokens or direct Method execution.
- For batches pass `steps` directly. MCP offers preflight, commit, rollback and history. Use `agent_batch.py` below for durable rollback records. A request digest alone cannot reconstruct the values. After a timeout correlate `requestId` and inspect the target.
- The examples below use the Python client. Stay with the selected client. Diagnose rejected or uncertain operations before proceeding.

For Python run `py agent_socket.py status`. With the `agentsocket-inspect` client put `--key-file` and the model's key path before the subcommand. Connect only to localhost and keep credentials private.

Check `ok`, `root`, `rootUuid`, `bridge`, `mode`, `canEdit`, `running` and `extensions`. On v2 verify `bridgeUuid` and `modelId` too. Ordinary writes require user authorization, the editable menu option (`允许修改`), `canEdit=true` and `running=false`. During a run only an explicitly authorized stop is permitted. The user controls the menu, window and saving. If conditions fail, report verified facts and pending steps. Leave snapshots untouched.

For `platform="16.0"`, check the parent Frame's coordinate system before creating objects. A typical 2D Frame with a top-left origin uses positive X and negative Y, for example `[4,-2,0]`. Check `AxesOrigin` and `ScalingFactor` for the actual Frame. An `outside_2d_frame` result means the position would cross the pixel origin.

## Locate and change objects

`.` is the Frame containing the bridge. Start with `py agent_socket.py list .`. Follow `next` through `total`, then use `py agent_socket.py inspect StationA`. Read `object.uuid`, type, origin, `fields.write` and the current value. Check existing names and intended use. Preserve the class and other instances when changing one instance.

Use each example independently. Substitute current paths and verified UUIDs. Check `ok` and read back values. Multiple steps may trigger existing controls and do not form a transaction.

| Task | Action and verification |
| --- | --- |
| Create | Verify parent, name and position. `py agent_socket.py create Buffer Holding 9 2 0 --parent .` takes coordinates in meters. Basic CLI `create` has no `--uuid`. Read back the parent and returned `object.uuid`. |
| Set an attribute | Read `py agent_socket.py get StationA ProcTime`. Run `py agent_socket.py set StationA ProcTime 5 --uuid $stationId` and reread the same field. Constant time is in seconds. Preserve nonconstant distributions. |
| Connect | Check peer endpoints and existing flow. Run `py agent_socket.py connect StationA Holding --uuid $stationId --to-uuid $bufferId`. Verify the Connector UUID, `from` and `to`. |
| Edit a cell | Read `py agent_socket.py cell Limits 1 2`. Run `py agent_socket.py setcell Limits 1 2 Accepted --uuid $tableId` and read back. Use one-based column then row, respect types and skip formulas. |
| Delete | Only delete a specifically authorized and verified object. Run `py agent_socket.py delete Holding --uuid $bufferId`. Check the parent and original UUID. Stop on inventory, connections or a nonempty Frame. Never expand the deletion. |

Basic creation supports Station, ParallelStation, Buffer, Store, Source, Drain, Frame, Variable and DataTable. Use only exposed fields. The CLI parses JSON. Use a Python string for numeric-looking text. The root and EventController are protected.

## Add custom members

Check the extension and `inspect.custom` first.

- `py agent_socket.py addattr StationA AS_TargetQty integer 12 --uuid $stationId` creates a scalar on one of the six material-flow types above. Supported types are integer, real, boolean, string and time. Verify the type and initial value.
- `py agent_socket.py addmethod StationA AS_Remaining --uuid $stationId` creates a fixed template only on a Station with integer `AS_TargetQty`. Inspect the definition without executing it. Use the separate Method workflow for custom source and controls.

## Maintain ordinary Methods and controls

Use only advertised extensions. Check the target scope, peer objects, calling convention, prior binding and authorization. For class children use `--frame` and `--frame-uuid` with relative paths. See `simtalk-engineering` and `model-change-management` for logic changes.

1. If a new Method is requested, use `py agent_socket.py methodcreate CheckQuality 3 2 0 --parent . --uuid $parentId`. For a new or existing Method, save the current source to a fresh file with `py agent_socket.py methodinfo CheckQuality --out original.simtalk`. Record `uuid`, `revision`, `inherited` and `newSyntax`.
2. Check an uncommitted candidate with `py agent_socket.py methodcheck CheckQuality --file candidate.simtalk --uuid $methodId`. Omit the file to check existing code. Require `ok=true`, `valid=true` and the original revision. The check skips business statements. It supports SimTalk 2.0 and common one-line signatures. It cannot establish path resolution, type correctness or runtime behavior.
3. Apply the exact reviewed source with `py agent_socket.py methodset CheckQuality --file candidate.simtalk --uuid $methodId --revision $revision`. To restore inheritance replace the file option with `--inherit`. The key directory must match the model directory for temporary UTF-8 staging. Reread source, inheritance and revision. A conflict requires reviewing the new live source.
4. Inspect `py agent_socket.py controlinfo Tester ExitCtrl`. Bind only an ordinary, same-level Method with no parameters or return value to EntranceCtrl or ExitCtrl. For an empty slot use `py agent_socket.py bind Tester ExitCtrl CheckQuality --uuid $stationId --method-uuid $methodId --expected none`. Replacement needs explicit authorization and the original Method UUID. Use `py agent_socket.py unbind Tester ExitCtrl --uuid $stationId --expected $methodId` to remove the binding. Add `--inherit` to restore inheritance. Recheck the binding and report syntax checks separately from verified material flow.

## Write DataTables

Inspect `tableinfo` for shape, types, read-only and inheritance flags. Use one-based column then row. Supported values include string, integer, real, time in seconds and boolean. Null clears a cell. Structural edits require simple tables without row indexes or formulas. Back up data and check table UUID. For class tables include `--frame` and `--frame-uuid`.

- `py agent_socket.py tableformat Limits --file columns.json --uuid $tableId` requires no data rows. Supply a JSON array of objects with `name` and `type`. Use unique nonempty names.
- `py agent_socket.py tablewrite Limits 1 1 --file rows.json --uuid $tableId --match $digest` takes a rectangular two-dimensional array. Obtain the digest from `tableread` on the same rectangle. Limit each request to 512 cells and the frame byte limit.
- `py agent_socket.py tableappend Limits --file rows.json --uuid $tableId --expected-height 4` appends complete rows. Replace 4 with the current height.
- `py agent_socket.py tableinsert Limits row 2 --uuid $tableId` inserts a row. Column insertion also needs a JSON definition in `--column`. Only on explicitly requested targets use `py agent_socket.py tabledelete Limits column 2 --uuid $tableId` or `py agent_socket.py tableclear Limits 1 2 2 1 --uuid $tableId`.
- Preview a full export with `py table_io.py import NewTable --uuid $tableId --file Limits.json`. After verification add `--apply`. Appending to an existing matching table also needs `--append`. A multi-frame failure can leave partial changes. Read back first.

## Run authorized experiments

Use `agentsocket-inspect` for controller and target identities. Check extensions, `rootUuid`, `controllerUuid`, `canControl` and current state. A stop requires `status.canStop`. Reset clears work in progress and triggers existing controls. Require explicit authorization. Receipts marked `snapshot=before` show the pre-command state. Query the actual clock and results afterwards.

- `py agent_socket.py simconfig --root-uuid $root --uuid $ec --end 60 --variant 1 --realtime false --if-state $state` sets an absolute end time in seconds. Set the variant only before initialization. Reread `stateToken`.
- `py agent_socket.py simstart --root-uuid $root --uuid $ec --if-state $configured` starts or resumes with a finite future end time. Never reset implicitly.
- `py agent_socket.py simstop --root-uuid $root --uuid $ec` requests a pause without end controls. Confirm the clock and stopped state.
- `py agent_socket.py simreset --root-uuid $root --uuid $ec --confirm-reset --if-state $stopped` requires a stopped simulation. Verify initialization, clock and variant.
- Preview with `py run_experiment.py StationA Outlet --end 60 --variant 1`. After authorization add `--root-uuid $root --uuid $ec --apply --out results.json`. On v2 pin `--model-id $modelId`. Select `--reset`, `--fast`, `--timeout 30` or `--stop-on-timeout` only as intended. Configuration changes persist. Record conditions, UUIDs, inventory and output. Leave saving to the user.

## Apply reversible batches

Check `batchcheck`, `changes`, `batch`, `rollback` and `changesAvailable`. The helpers ship with `agentsocket-inspect`. Supply `--key-file` before subcommands. Read field values, UUIDs, origins and affected classes first. Use trusted local JSON, for example `[{"op":"set","path":"StationA","attr":"ProcTime","expect":6,"value":5}]`. Time is in seconds.

1. Preview in read-only mode with `py agent_batch.py preview --file plan.json`. Check UUID, type, `before`, `value`, `wasInherited` and `inherit`. Eligible operations are reversible scalar `set` and nonempty scalar `setcell`. Avoid duplicate targets, distributed times, read-only or inherited tables and formulas. Choose one model scope or a registered class with `--frame` and `--frame-uuid`.
2. For an authorized plan run `py agent_batch.py apply --file plan.json --root-uuid $root --match $preview --journal change.jsonl` using the previous match and identical scope. Up to 256 steps are split by byte count into groups of at most 16. Save previous values before submission and verify each group. Never retry a partial interruption automatically.
3. Check `py agent_batch.py review --journal change.jsonl`. Preview `py agent_batch.py rollback --journal change.jsonl` before adding `--apply --match $reverse --out undo.jsonl` for authorized recovery. Verify values and inheritance. Stop on conflict. Keep the original credential and journals local. Journals contain plaintext business data.
4. Low-level commands are `py agent_socket.py batchcheck --file steps.json`, `py agent_socket.py batch --file pinned.json --root-uuid $root --match $digest` and `py agent_socket.py rollback --file inverse.json --root-uuid $root --match $reverseDigest`. Use the corresponding `batchcheck` digest separately from the local preview match. Pin each UUID. Inverse steps need `expect`, `expectInherited`, `expectType` and `expectShape` for cells. Prefer the batch helper for inverse steps. Handle creation, deletion, connections, controls, Methods and structural edits separately.
5. For saved models use `py spp_backup.py backup work.spp --out snapshot.spp`, `py spp_backup.py verify snapshot.spp` and `py spp_backup.py restore snapshot.spp --out recovered.spp`. Preserve the manifest and restore to a new file. Unsaved edits are excluded.

Report paths, UUIDs, old and verified new values and any unfinished work. On timeouts, disconnects or UUID conflicts, suspend writes and recheck the original identity. An empty error history never justifies replay. Changes remain in memory until the user saves.

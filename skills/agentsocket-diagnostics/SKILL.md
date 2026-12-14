---
name: agentsocket-diagnostics
description: Diagnose local Siemens Plant Simulation AgentSocket connection failures, access denials, UUID conflicts, unsupported operations, SimTalk errors, possible modal dialogs and uncertain writes. Use to verify outcomes and recover interrupted runs or batches.
metadata:
  agentsocket-version: "2.0"
---

# Diagnose AgentSocket failures

Record the operation, time, path, original UUID, intended value, error code and request ID when available. Exclude keys and sensitive payloads. Pause further writes whenever a result is uncertain.

Check `ps_status` or `py agent_socket.py status` first. With the shared `agentsocket-inspect` client, supply `--key-file` and the local key path before the subcommand. Verify `ok`, `root`, `rootUuid`, `bridge`, `mode`, `canEdit`, `running`, `simTime` and `extensions`. On v2 check `bridgeUuid` and `modelId`.

## Diagnose Plant Simulation 16.0

- A model version 2404 warning while loading a class in 16.0 means the wrong binary was selected. Use the native 16.0 class folder under `components/ps16` and check the patch level in an empty model first. Keep 2404 upgrade Methods out of this class.
- `outside_2d_frame` rejects creation before derivation. Check the Frame's `AxesOrigin` and `ScalingFactor`. With a top-left 2D origin, moving down uses negative Y. List the parent and confirm the intended location before changing the request.
- Protected Method source access can return `model_error` on 16.0. Preserve source protection. If IDs changed, check the bridge instance and saved registry. Never clear `ASIds` to bypass a conflict.

## Diagnose MCP

Run `ps-mcp doctor --model "Work.spp"` in the configured environment. It checks local settings. Add `--probe` for a live request. Use `ps_query` with `health`, `errors` or `changes` according to the advertised extensions and history flags. Never substitute a COM session for a failed connection.

- `identity_unavailable` means the file cannot be verified. Check the component version. For a legacy component, use directory selection only when permitted by project rules and independently verify the root and instance.
- For `model_mismatch` or `model_id_mismatch` check the open file, Save As location, path case and port. For `--model` use the path used to open the file. The client checks both the selected absolute path and the path it resolved to at selection. A changed drive mapping requires fresh verification. Never drop file verification to clear a mismatch.
- `invalid_arguments` indicates a local argument or frame-length rejection before dispatch of the target operation. `write_unconfirmed` means the outcome is unknown. Correlate `requestId` with `changes` and read back the target. Do not switch clients to retry.
- Check the installed component for `extension_unavailable`. `mcpReadOnly=true` hides the write tool. Check the model's `canEdit` independently.

## Interpret evidence

- If supported, run `py agent_socket.py health`. Check `controllerState`, `simTime`, `consoleLogActive`, `historyAvailable`, `latest` and `lastError`. Null `simulationError` and `dialogOpen` mean unknown. On older components use status and object reads.
- If `errors` is available with `historyAvailable=true`, run `py agent_socket.py errors`. If `latest` was 12, use `py agent_socket.py errors --after 12` next. Match `errorSeq` to `seq` and the request `id`. History is shared across connections and may survive a save. Verify the instance and avoid attributing another request's failure to this one.
- The history retains 20 failed dispatch summaries. `truncated` indicates lost earlier entries. For `cursorAhead` recheck the model and instance, then restart at zero. Inspect the immediate response for authentication, parsing, diagnostic commands, individual bulk failures and full error text. A missing entry cannot prove success.
- For `history_unavailable` check whether only ASDispatch was upgraded. A full v1.4.1 upgrade includes matching AgentSocketCallback and ASOnError methods and preserves ASHandle.ErrorHandler. Follow the release procedure for an authorized upgrade.

## Respond to errors

For Method edits, `stage_missing` calls for checking the key and model directories. `stage_changed` indicates a digest mismatch. After `revision_conflict` or `binding_conflict` reread source, revision and binding. Stop on `syntax_error` or `unsupported_signature`. A successful check still leaves behavior to verify.

| Symptom | Action |
| --- | --- |
| Refusal, silence or `client_error` | Check the open model, instance Socket, local access and port. Default is 127.0.0.1 port 30012, one instance per port. Keep class templates off, preserve access settings and avoid external ports. A timeout alone cannot identify a dialog. |
| `key_missing` or `unauthorized` | Compare paths and existence only. The client defaults to the script directory. Never print, overwrite or regenerate an existing key for troubleshooting. |
| `unknown_op` or CLI argument failure | Compare `extensions` with `py agent_socket.py --help`. Use supported `inspect` and `get` fields. Report absent capabilities. |
| `read_only` or `model_busy` | Continue with permitted reads. The user controls the menu and simulation. `fields.write` alone grants no authority. |
| `not_found`, `protected` or `library_protected` | Check parent and registration with `list` for model paths, `liblist` for absolute Basis paths and `framelist` for managed Frame children. |
| `field_not_allowed`, `field_read_only` or `unknown_member` | Check `inspect`, available `members` and each bulk result. Avoid executing members to probe values. |
| `model_error` | ASOnError through ASHandle.ErrorHandler can report errors in the request call chain. Preserve `message` and `line`. Text may be truncated and paths or IDs absent. Match the executing Method and source revision before interpreting line numbers. |
| UUID conflict, duplicate name, disconnection or incomplete response | Verify outcomes below. Never substitute a fresh UUID to force a retry. Existing controls may have produced side effects. |

## Verify uncertain writes

Reconnect to the same model and scope. A snapshot describes the saved state only.

| Request | Read-only verification |
| --- | --- |
| Create, derive or instantiate | Read all parent pages. Compare name, type, origin, UUID and internal contents. A name alone is insufficient. |
| Change attribute, table or custom member | Find the original UUID and compare the previous and requested field, cell or definition. |
| Connect | Check the Connector, direction and endpoint identities in the same parent. |
| Delete | Check the original parent and UUID. If the object is gone, leave any replacement with the same name untouched. |

Report the evidence as verified, unchanged, partial or unknown. Do not replay an unconfirmed write. No rollback occurs automatically.

## Observe errors and dialogs

`status.ok=true` proves the status request succeeded. Independent entrance controls, background methods, debuggers and modal dialogs may bypass the request chain. A stationary clock can also indicate a pause, exhausted events or a wait.

1. Use the local or bundled `py watch_agent.py --samples 5 --interval 1` for bounded observation. Supply `--key-file` as needed. The observer falls back to status on old components. After a timeout, report only collected evidence.
2. On Windows, `windows.available` requires matching the loopback connection to the Plant Simulation process and completing inspection. `dialogs` counts visible standard top-level dialogs. `disabledOwners` suggests modality and `debugHints` reflects title matches. Ordinary dialogs may count. Zero cannot rule out transient dialogs or embedded debuggers.
3. For a designated local console log add `--console-log .\console.log`. The observer matches English 2404 Method errors in the last 64 KiB. Correlate `console.lastMatch` by time, path and line. A match may belong to another copy or an earlier run.

Leave the user window and dialogs alone. Use supplied screenshots, logs, Method paths and line numbers. State any remaining uncertainty. For authorized reproduction on an isolated copy, verify process ownership and use a separate port. On 2404, consider `SetStopSimulationOnError(1)` and `OpenConsoleLogFile` before reproduction, then compare `HasSimulationError` with the log. Suppressing message boxes cannot prove success. Never apply those settings to the user window.

## Interrupted experiments

`end_reached` confirms the target clock only. `stopped_early` indicates an early stop. `events_exhausted` means an initialized controller has no next event before reaching the target. Check `noNextEvent`, `nextEventTime`, work in progress and endpoint statistics for completion or blocking.

`timeout` ends observation. `timeout_stop_requested` records a pause request and `timeout_stopped` confirms a stop. After `state_changed` or `command_unconfirmed` recheck the root, controller, clock, variant and target UUIDs. Cross-check window and log evidence when global simulation error status is unknown.

## Batch recovery and backups

- Distinguish `errorSeq` from `changeSeq`. In a batch failure, `index` identifies the failed step, `attempted` tracks attempts and `completed` counts earlier verified steps. Observers and controls may still change values after acceptance.
- Run `py agent_batch.py review --journal change.jsonl` from `agentsocket-inspect`. `before` means the previous value is present. `after` confirms a write still matches. Skip `not_submitted` and `not_attempted`. A `conflict` or `unconfirmed` result blocks automatic rollback planning. For missing receipts match request ID, operation, scope and count against acceptance history. Insufficient evidence precludes replay.
- Keep the original JSONL, key and model identity. Entries are verified line by line. After interrupted rollback, review the original journal and preview remaining changes again. Inverse writes do not restore external effects, simulation state or independent controls. For disk recovery verify the manifest and restore to a new file.

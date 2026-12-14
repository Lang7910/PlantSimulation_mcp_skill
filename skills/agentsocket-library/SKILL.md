---
name: agentsocket-library
description: Browse the Plant Simulation Class Library, create managed folders and derived classes, build and connect objects inside a Frame class, instantiate custom classes and verify inheritance through AgentSocket. Use for reusable components and class versus instance impact analysis.
metadata:
  agentsocket-version: "2.0"
---

# Work with classes and instances

For MCP, begin with `ps_status`. Use `ps_query` for `liblist`, `framelist` and `frameinspect`. Verify arguments with `ps_help`. For authorized `ps_edit` requests put `root_uuid` and the v2 `model_id` at the top level. Put `frameUuid`, `classUuid`, `uuid` and other operation fields in `params`.

For Python, start with `py agent_socket.py status`. With the shared `agentsocket-inspect` client, put `--key-file` and the model's key path before each subcommand. Connect locally and never reveal a key. Verify `ok`, `root`, `rootUuid`, `bridge`, `mode`, `canEdit`, `running`, available v2 identity fields and every required entry in `extensions`.

Browse in read-only mode. Changes require authorization for the exact scope, a menu that permits changes, `canEdit=true` and `running=false`. The user controls the menu, simulation and saving. Leave the window and PSFM alone. Keep instance changes local. For class changes, inspect `state.NumChildren` with `frameinspect` and trace inheritance on affected instances. The direct child count can understate the impact.

## Identify the root

| Operation | Meaning of `.` | How to locate the target |
| --- | --- | --- |
| `liblist`, `libcreate` | Basis | Use absolute folder paths such as `.ProcessLib`. The parent UUID is at the top level of `liblist`. |
| `frame*` | The selected Frame class | Supply the absolute class path first, then relative paths inside that class. Verify both class and child identities. |
| `list`, `inspect`, `instantiate` | The Frame containing the bridge | For `instantiate` use an absolute source class and a model-relative destination parent. |

## Build a reusable class

Use only the requested steps. Replace names, coordinates and IDs. Inspect current values, names, connections and UUIDs first. Follow `next` with `--offset` through `total`. Check `ok` and read back each change before proceeding.

1. Get `$basisId` with `py agent_socket.py liblist .`. At Basis only folders can be created. Run `py agent_socket.py libcreate . Folder ProcessLib --uuid $basisId`. Recheck `managed=true` and `$folderId` using `py agent_socket.py liblist .ProcessLib`. The bridge tracks folders in `ASLibraryFolders` and checks the parent chain. Unregistered folders allow browsing only.
2. Run `py agent_socket.py libcreate .ProcessLib Frame InspectUnit --uuid $folderId`. Other types include Folder, Method, Variable, DataTable, Station, ParallelStation, Buffer, Store, Source and Drain. Methods start as blank templates. Check UUID, type, path and origin.
3. Use `py agent_socket.py framelist .ProcessLib.InspectUnit` and `py agent_socket.py frameinspect .ProcessLib.InspectUnit .`. Record `$frameId`. For a child of the class root, `$parentId` equals that ID. For deeper children read the actual parent UUID.
4. Set `$frame` to `.ProcessLib.InspectUnit`. Get object IDs from the class and source class IDs from `liblist`. Verify both endpoints for connections.

| Task | Example |
| --- | --- |
| Create an object | `py agent_socket.py framecreate $frame Station Tester 4 0 0 --frame-uuid $frameId --uuid $parentId` |
| Add an interface | `py agent_socket.py framecreate $frame Interface Inlet 0 0 0 --side Left --position 50 --frame-uuid $frameId --uuid $parentId`. Position ranges from 0 to 100. |
| Insert a managed non-Frame class | `py agent_socket.py frameinstantiate $frame .ProcessLib.LimitsTemplate Limits 2 3 0 --frame-uuid $frameId --uuid $parentId --class-uuid $tableClassId` |
| Read and set an attribute | `py agent_socket.py frameget $frame Tester ProcTime` and `py agent_socket.py frameset $frame Tester ProcTime 6 --frame-uuid $frameId --uuid $stationId` |
| Read and set a cell | `py agent_socket.py framecell $frame Limits 1 1` and `py agent_socket.py framesetcell $frame Limits 1 1 Note --frame-uuid $frameId --uuid $tableId` |
| Connect peers | `py agent_socket.py frameconnect $frame Inlet Tester --frame-uuid $frameId --uuid $entryId --to-uuid $stationId` |
| Instantiate in the model | `py agent_socket.py instantiate $frame InspectUnit1 2 -11 0 --parent . --uuid $parentUuid --class-uuid $frameId`. Read `$parentUuid` with `inspect .`. |

## Verify behavior and inheritance

Read the class with `framelist`, `frameget` and `framecell`. For the instance use `py agent_socket.py list InspectUnit1` and `py agent_socket.py get InspectUnit1 Origin`. Trace individual attributes with `inheritance` when available. Report structure, external material flow and business logic separately.

The interface does not support deleting classes or their children, overwriting existing classes, nesting managed Frame instances inside Frame classes or sending source directly over the socket. Steps do not roll back automatically. After a timeout, conflict or partial success, inspect the prior UUIDs, parent lists, error sequence and Method location. Check for constructor side effects. Identify in-memory changes and unverified impacts.

From v1.5, manage ordinary Methods and entrance or exit controls in a registered Frame using `agentsocket-modeling`. Pass `--frame $frame --frame-uuid $frameId` with relative paths and the child UUID. After binding, check `controlinfo` and `methodinfo` on the class and at least one instance. The instance must point to its own peer Method.

## Connect ports and edit a managed class in batches

On v2, check `portconnect`. Run `py agent_socket.py portconnect Feed InspectUnit1.Inlet --uuid $feed --to-uuid $port --unit-uuid $unit --root-uuid $root` for a peer connected to a free, internally wired inlet. Connect outlets in the downstream direction. Verify both endpoint UUIDs, the owning instance and internal direction first. Then check `portUuid`, `unitUuid`, `outbound`, the Connector and port neighbors. An outer Connector may display only the Frame.

For a single managed class, use the batch preview and apply workflow from `agentsocket-modeling` with identical `--frame $frame --frame-uuid $frameId` scope and relative targets. Journals pin the class and bridge. Check inherited values and local overrides before editing. Read representative instances after applying or undoing changes.

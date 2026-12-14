# AgentSocket v2.0 command matrix

Grouped by first release. Check each capability against the live `status.extensions` list.
Writes require user authorization and an editable menu. Ordinary writes require `canEdit=true` and a stopped simulation. During a run only an authorized pause with `canStop=true` is permitted.

| First release | Reads | Writes |
| --- | --- | --- |
| Base | `status`, `list`, `inspect`, `get`, `cell` | `create`, `set`, `setcell`, `connect`, `delete` |
| v1.1 | — | `addattr`, `addmethod` |
| v1.2 | `liblist` | `libcreate` |
| v1.3 | `framelist`, `frameinspect`, `frameget`, `framecell` | `framecreate`, `frameset`, `framesetcell`, `frameconnect`, `frameinstantiate`, `instantiate` |
| v1.4 | `members`, `attributes`, `methods`, `controls`, `custom`, `getmany`, `getall`, `inheritance`, `distribution` | — |
| v1.4.1 | `health`, `errors` | — |
| v1.5 | `methodinfo`, `methodcheck`, `controlinfo` | `methodcreate`, `methodset`, `bind`, `unbind` |
| v1.6 | `tableinfo`, `tableread` | `tableformat`, `tablewrite`, `tableappend`, `tableclear`, `tableinsert`, `tabledelete` |
| v1.7 | `simstate`, `results` | `simconfig`, `simstart`, `simstop`, `simreset` |
| v2.0 | `batchcheck`, `changes` | `batch`, `rollback`, `portconnect` |

`init-key` creates a new local credential without a socket request. Preserve any existing key.

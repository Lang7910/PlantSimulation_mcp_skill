# AgentSocket v2.0 命令对照

按首次提供版本分组。对每个扩展单独核对在线 `status.extensions`，不按文件名推断。
写入需要用户授权且菜单允许修改。普通写入要求 `canEdit=true` 且仿真停止。运行时只允许 `canStop=true` 的已授权暂停请求。

| 首次提供 | 查询 | 写入 |
| --- | --- | --- |
| 基础 | `status`、`list`、`inspect`、`get`、`cell` | `create`、`set`、`setcell`、`connect`、`delete` |
| v1.1 | — | `addattr`、`addmethod` |
| v1.2 | `liblist` | `libcreate` |
| v1.3 | `framelist`、`frameinspect`、`frameget`、`framecell` | `framecreate`、`frameset`、`framesetcell`、`frameconnect`、`frameinstantiate`、`instantiate` |
| v1.4 | `members`、`attributes`、`methods`、`controls`、`custom`、`getmany`、`getall`、`inheritance`、`distribution` | — |
| v1.4.1 | `health`、`errors` | — |
| v1.5 | `methodinfo`、`methodcheck`、`controlinfo` | `methodcreate`、`methodset`、`bind`、`unbind` |
| v1.6 | `tableinfo`、`tableread` | `tableformat`、`tablewrite`、`tableappend`、`tableclear`、`tableinsert`、`tabledelete` |
| v1.7 | `simstate`、`results` | `simconfig`、`simstart`、`simstop`、`simreset` |
| v2.0 | `batchcheck`、`changes` | `batch`、`rollback`、`portconnect` |

`init-key` 只在本机生成新密钥，不是 Socket 请求。不要用它替换现有凭据。

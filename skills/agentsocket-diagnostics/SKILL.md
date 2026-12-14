---
name: agentsocket-diagnostics
description: 诊断 Siemens Plant Simulation AgentSocket 连不上、权限拒绝、UUID 冲突、命令缺失、SimTalk 报错、弹窗阻塞和写入超时。用于确定一次操作是否生效、哪些错误能在线感知以及如何安全恢复。
metadata:
  agentsocket-version: "2.0"
---

# AgentSocket 故障诊断

先保留故障请求的操作名、时间、路径、原 UUID、期望值、错误码和可得的请求 ID，排除密钥及敏感正文。写请求结果未知时暂停后续写入。通过 MCP 时先查看 `ps_status`，Python 客户端用 `py agent_socket.py status`。用随 `agentsocket-inspect` 提供的客户端时在子命令前加 `--key-file` 指向模型目录的密钥文件。核对 `ok`、`root`、`rootUuid`、`bridge`、`mode`、`canEdit`、`running`、`simTime`、`extensions`。

## MCP 诊断

在配置 MCP 的环境执行 `ps-mcp doctor --model "工作模型.spp"`，默认只检查本地设置。追加 `--probe` 才会查询实例。在线用 `ps_query` 的 `health`、`errors`、`changes`，按实际扩展和日志标志选择。连接失败不能启动 COM 代替用户正在使用的模型。

- `identity_unavailable` 表示无法校验指定文件。先确认组件版本，旧版可按项目约定改用目录连接并人工核对根和实例。`model_mismatch` 和 `model_id_mismatch` 时检查另存位置、路径大小写、端口和实际打开的模型。
- `invalid_arguments` 表示本地参数或报文长度校验拒绝，目标命令尚未发出。`write_unconfirmed` 表示无法确定写入结果。保存 `requestId`，关联 `changes` 的请求编号并回读。不得自动换入口重试。`extension_unavailable` 时核对组件部署版本。`mcpReadOnly=true` 说明 MCP 隐藏了写工具，模型自身模式另看 `canEdit`。

## 选择能得到的证据

- 先核对在线 `extensions`。开放 `health` 时运行 `py agent_socket.py health`，看 `controllerState`、`simTime`、`consoleLogActive`、`historyAvailable`、`latest`、`lastError`。`simulationError=null`、`dialogOpen=null` 均表示未知。旧版保持 `status` 加对象回读。
- 若开放 `errors` 且 `historyAvailable=true`，先用 `py agent_socket.py errors`。假如上次返回的 `latest` 是 12，后续用 `py agent_socket.py errors --after 12`。将回包的 `errorSeq` 与条目 `seq`、可得的 `id` 关联。先确认同一实例。记录在连接之间共享，可能随保存保留。不要把其他请求的最近错误归因于本次写入。
- 保留最近 20 条已进入操作分发的失败摘要。`truncated` 表示遗漏较早记录。`cursorAhead` 时重新核对模型和实例，再从 0 开始。鉴权、解析、诊断命令本身及批量回包内单项失败另查即时响应。错误正文只在即时回包里。缺失记录不能证明成功。
- `history_unavailable` 常见于只更新 ASDispatch 的旧组件。v1.4.1 完整升级还要更新同版的 AgentSocketCallback 与 ASOnError，保留 ASHandle.ErrorHandler。用户确认升级后再按发布说明操作。

## 按错误处理

更新普通 Method 时，`stage_missing` 要核对密钥所在目录与模型目录，`stage_changed` 表示临时文件摘要不匹配。`revision_conflict` 或 `binding_conflict` 先回读源码、版本或原绑定。`syntax_error` 与 `unsupported_signature` 都要停止写入，语法通过后仍需验证业务逻辑。

| 现象 | 处理 |
| --- | --- |
| 拒绝连接、无响应、`client_error` | 检查用户打开的目标模型、实例 Socket 的 On、端口及本机访问设置。默认客户端连接 127.0.0.1 端口 30012，同端口只启用一个实例。保持类模板关闭。不开放外网端口，不代改权限。超时本身无法判定是否有弹窗 |
| `key_missing`、`unauthorized` | 确认模型文件所在目录与客户端所指的密钥文件对应。默认客户端读脚本同目录。只核对路径和文件是否存在，不显示内容、不覆盖、不为排障重置已有密钥 |
| `unknown_op` 或 CLI 不认识参数 | 核对在线 `extensions` 与本地 `py agent_socket.py --help`。旧组件可用 `inspect`、`get` 读取已支持字段。未开放的能力如实说明，不能凭协议号推断 |
| `read_only`、`model_busy` | 保持只读查询。由用户控制菜单和运行状态。即使 `fields.write` 列出字段也要满足当前授权和 `canEdit` |
| `not_found`、`protected`、`library_protected` | 分清模型相对路径、Basis 绝对目录和受管 Frame 内路径。用相应的 `list`、`liblist`、`framelist` 检查父级和登记范围 |
| `field_not_allowed`、`field_read_only`、`unknown_member` | 查 `inspect` 和已开放的 `members`。批量结果逐项检查。不能用动态调用方法来尝试读值 |
| `model_error` | 请求调用链中的 SimTalk 错误可被 `ASHandle.ErrorHandler` 对应的 `ASOnError` 返回。保留 `message` 和 `line`。消息可能截断，路径和请求 ID 可能缺失。先核实所用代码版本及执行中的方法，不把行号直接套到另一版源码 |
| UUID 不匹配、对象重名、断线、响应不完整 | 核实下表中的实际状态，不替换为新 UUID 强行重试。已有控制方法可能已产生部分副作用 |

## 写入结果如何核实

重新连接先核对同一模型和作用域。快照只能说明保存时的状态。

| 原请求 | 只读核实 |
| --- | --- |
| 新建、派生、实例化 | 列出父级所有页，检查同名项、类型、来源、UUID 和内部内容。仅名称相同不能证明本次创建成功 |
| 改属性、表格或自定义成员 | 按原 UUID 查对象及原字段、单元格或成员定义，比较原值与目标值 |
| 连线 | 在同一父级检查 Connector、方向及两端对象身份 |
| 删除 | 查原父级和目标 UUID。原对象已消失时不能再对同名替代对象发删除 |

报告“已回读符合目标”“仍为旧值”“部分生效”或“无法确认”，分别说明证据。没有确认前不重放写入。接口无自动回滚。

## 仿真中的错误和弹窗

`status.ok=true` 只证明本次状态查询成功。独立触发的入口控制、后台方法错误、调试器和模态对话框可能不经过 Socket 请求。时钟不变也可能是暂停、事件耗尽或等待。

1. 若本地有 `watch_agent.py`，用 `py watch_agent.py --samples 5 --interval 1` 做有限次观察。可用项目脚本或 `agentsocket-inspect` 随附工具，后者用 `--key-file` 指向模型同目录的本机密钥。旧组件自动退回 status。超时后只查看已经取得的证据。
2. Windows 下 `windows.available` 表示是否识别到本次回环连接对应的 Plant Simulation 进程并完成检查。`dialogs` 是可见顶层标准对话框数，`disabledOwners` 提示可能存在模态窗口，`debugHints` 是标题线索。普通对话框也可能被统计。零计数不能排除短暂弹窗或内嵌调试器。
3. 如有用户指定的本机控制台日志，可加 `--console-log .\console.log`。只匹配最后 64 KiB 中的 2404 英文方法错误。用 `console.lastMatch` 的时间、方法路径及行号核对本次运行。日志可能属于旧副本或上次运行，不把匹配结果当作本次请求的返回值。

- 用户窗口保持原状，不通过 COM 接管或自动点击弹窗。使用已提供的弹窗截图、控制台日志、方法路径和行号核实。缺少证据时明确哪些现象尚无法确认。
- 仅在任务需要且已授权的隔离副本中，按项目测试流程确认新进程归属，使用独立端口。2404 可在复现前启用 `SetStopSimulationOnError(1)` 和 `OpenConsoleLogFile`，再核对 `HasSimulationError` 与控制台记录。单独抑制消息框并不能证明仿真没有出错。不要对用户窗口应用这些设置。

## 实验中断

实验工具的 end_reached 只说明时钟到达目标。stopped_early 提示提前停止，events_exhausted 表示控制器已初始化但没有下一事件且尚未到目标时间。结合 noNextEvent、nextEventTime、在制品和端点统计区分生产完成与物料阻塞。timeout 代表观察到期，timeout_stop_requested 和 timeout_stopped 分别表示发出暂停及确认停止。遇到 state_changed 或 command_unconfirmed，核对根、控制器、时钟、变体及目标 UUID 后再决策。simulationError=null 表示无法确定全局错误。只观察错误记录可能遗漏其他事件链，按上面的日志和窗口线索交叉核对。

## 批次异常与备份恢复

- 区分错误序号 errorSeq 和受理序号 changeSeq。错误摘要中 index 为失败步骤，attempted 为已尝试到的步骤，completed 为此前回读通过的步数。仅受理的回执不能证明观察器或控制代码没有再次改值。
- 用 `agentsocket-inspect` 随附的 `py agent_batch.py review --journal change.jsonl` 核对。before 为已处于原值，after 为已确认写入且仍符合目标，not_submitted 和 not_attempted 不应回退。conflict 或 unconfirmed 会阻止自动生成可执行回退计划。回执缺失时按原编号、操作、作用域和条数交叉核对模型受理记录，证据不足时不要重放。
- 保留原始 JSONL，记录逐行校验，不能用其他密钥或另存路径直接恢复。回退中断后重查原记录，重新预览尚待恢复的项目。对象外部的连带影响、仿真运行状态和独立业务控制不在逆向写入范围内。需要磁盘恢复时验证清单并恢复到新文件，不覆盖当前文件。

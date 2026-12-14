---
name: agentsocket-diagnostics
description: 诊断 Siemens Plant Simulation AgentSocket 连不上、权限拒绝、UUID 冲突、命令缺失、SimTalk 报错、弹窗阻塞和写入超时。用于确定一次操作是否生效、哪些错误能在线感知以及如何安全恢复。
metadata:
  agentsocket-version: "1.4"
---

# AgentSocket 故障诊断

先保留故障请求的操作名、时间、路径、原 UUID、期望值、错误码和可得的请求 ID，排除密钥及敏感正文。写请求结果未知时暂停后续写入。只在本机用项目客户端执行 `py agent_socket.py status`。用随 `agentsocket-inspect` 提供的客户端时在子命令前加 `--key-file` 指向模型目录的密钥文件。核对 `ok`、`root`、`rootUuid`、`bridge`、`mode`、`canEdit`、`running`、`simTime`、`extensions`。

## 先判断证据来自哪里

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

`status.ok=true` 只证明本次状态查询成功。独立触发的入口控制、后台方法错误、调试器和模态对话框可能不经过 Socket 请求。时钟不变也可能是暂停、事件耗尽或等待。当前接口没有全局错误流或弹窗列表。

- 用户窗口保持原状，不通过 COM 接管或自动点击弹窗。使用已提供的弹窗截图、控制台日志、方法路径和行号核实。缺少证据时明确哪些现象尚无法确认。
- 仅在任务需要且已授权的隔离副本中，按项目测试流程确认新进程归属，使用独立端口。2404 可在复现前启用 `SetStopSimulationOnError(1)` 和 `OpenConsoleLogFile`，再核对 `HasSimulationError` 与控制台记录。单独抑制消息框并不能证明仿真没有出错。不要对用户窗口应用这些设置。

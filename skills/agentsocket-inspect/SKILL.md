---
name: agentsocket-inspect
description: 通过 Siemens Plant Simulation 的 AgentSocket 本机接口连接用户已打开的模型，查看实时状态、在制品、写入记录、仿真结果、对象属性、方法签名、控制绑定和继承来源，或导出成员浏览表。适用于在线查询和接口能力识别。仅分析已保存的 PSFM 时用 flowsimulation-core。
metadata:
  agentsocket-version: "2.0"
---

# AgentSocket 实时查询

## 新项目接入

使用已保存的本机工作模型。新项目从完整仓库的 `components/AgentSocket.psobj` 导入类库，在协作根 Frame 放置一个 `.AgentSocket.AgentSocket` 实例，保持只读，保存。若模型已经有实例，先核对版本。用户需要初始化时，在仓库根运行 `py setup_project.py "工作模型.spp"`，只创建缺失的同目录密钥。由用户开启实例 Socket，再运行 `py setup_project.py "工作模型.spp" --check` 校验 v2 文件身份。仅安装技能时可以用下面的客户端和 `--key-file` 指向模型目录，首次创建密钥用 `init-key`。已有密钥不可重建。详细步骤见完整仓库的 QUICKSTART.md。

## 选择客户端

直接使用本技能的 Python 客户端或仓库的 AgentSocket MCP，两者连接同一模型实例。MCP 第一次在线调用用 `ps_status`。确认 `fileVerified` 和模型身份，目录连接还需人工核对当前实例。离线 `ps_help` 列出已实现命令，传 `operation` 查看参数。按实际 `extensions` 决定可否使用。

- MCP 使用 `ps_query` 的 `operation` 与 `params`，v2 可在外层传 `model_id` 固定身份。例如 `{"operation":"get","params":{"path":"EventController","attr":"SimTime"}}`。命令中的复合字段用 `frameUuid`、`classUuid` 等原名。
- 分页用返回的 `next` 传给下一页的 `offset`。MCP 不接受本机文件、密钥、服务器地址或 `--all` 参数。导出文件、长期观察、带日志的批次与 SPP 备份使用本技能配套的脚本。
- 下列 Python 示例与 MCP 使用同一套组件命令。发生故障先诊断已选连接，不能转到 COM 打开另一份模型。

## 先确认连接的模型

1. 直接调用 Python 时，第一条在线请求是 `py agent_socket.py status`。可使用项目指定的已核验版本，或用本技能的 [客户端](scripts/agent_socket.py) 和 [浏览表工具](scripts/browse_members.py)。两者仅需 Python 3.10+ 标准库。下文示例均在项目目录执行。
2. 核对 `ok`、`root`、`rootUuid`、`bridge`、`mode`、`canEdit`、`running`、`simTime` 和 `extensions`。另存副本可能保留相同 UUID，必要时用特征对象核实。用户控制实例 Socket 和下拉菜单，查询保持现有模式。连接失败要说明未取得实时数据，另列快照的来源和时间。
3. 以在线 `extensions` 逐项判断扩展能力。协议号 `1`、客户端版本和模型文件名都不能证明某个命令已部署。见[命令与版本对照](references/capabilities.md)。旧组件可先用 `list`、`inspect` 和开放的单项 `get`，不要因某个命令缺失就把字段当成空值。

客户端只连接本机，默认端口 30012。密钥默认从脚本同目录读取。使用技能内的客户端时，把 `$client` 设为该脚本的完整路径，在模型目录运行 `py $client --key-file .\.agentsocket.key status`，并对后续命令保留同一参数。只传路径，不展示、复制或随模型分发密钥。不接管窗口，不写 PSFM。

核实运行或报错时，若对应扩展存在，查 `py agent_socket.py health` 和 `py agent_socket.py errors`。需要连续观察时用随附的[本机观察工具](scripts/watch_agent.py)，例如 `py watch_agent.py --samples 5 --interval 1`。该脚本同样支持 `--key-file`。请求历史不涵盖独立的仿真错误，窗口提示和日志证据按 `agentsocket-diagnostics` 解释。

## 选择查询

以下名字均为示例，先按实际模型替换。`.` 是 AgentSocket 实例的外层 Frame。用真实子节点路径，不进入接口自身。

| 目标 | 命令 |
| --- | --- |
| 逐层找对象和连接线 | `py agent_socket.py list . --offset 0`，若 `next < total` 则用返回的 `next` 继续。Connector 看 `from`、`to` |
| 了解对象 | `py agent_socket.py inspect 加工A`，看 `object.uuid`、`fields`、`state`、`custom` |
| 当前时钟或在制品 | `py agent_socket.py get EventController SimTime`、`py agent_socket.py get 加工A NumMU` |
| 表格单元或普通未加密 Method 的正文 | `py agent_socket.py cell 检验标准 1 2`（列、行从 1 起）、`py agent_socket.py get 工艺计算 Program` |
| 全部成员与可读值 | `py agent_socket.py members 加工A --all`、`py agent_socket.py getall 加工A --all`，按名称关联，分别报告条目数、读到的值和失败项 |
| 分类查看 | `py agent_socket.py attributes 加工A --all`、`py agent_socket.py methods 加工A --all`、`py agent_socket.py controls 加工A --all`、`py agent_socket.py custom 加工A --all` |
| 一次查几个值 | `py agent_socket.py getmany 加工A ProcTime EnergyCurrentState EntranceCtrl`，每次 1 到 50 项，逐项检查 `ok`、`error` 和 `value` |
| 值从哪一层继承 | `py agent_socket.py inheritance 质检单元1.检测设备 ProcTime`，核对 `chain`、`source`、`sourceUuid` |
| 分布及参数 | `py agent_socket.py distribution 加工A ProcTime`，不抽样。省略字段名可分页列出分布 |

- 工时等分布字段的 `value` 可以是格式化文本。实测给常量 ProcTime 写入 4 秒，回读返回 `distribution="Const"` 和 `value="0:04"`。核对分布类型、单位和等效时间，不能把显示文本与数字直接比较。非恒定分布按参数文本核对。
- 目录里有名字不代表可取值。控制槽只读绑定，方法只读签名，不能通过动态求值探测可执行成员。按 `readable` 和实际回包判断，保留零、false、空引用与失败的区别。
- 扩展查询可加 `--uuid` 固定对象身份，查受管 Frame 类内对象可加 `--frame .工艺库.质检单元 --frame-uuid $frameId` 并使用类内相对路径。需要跨页时从零开始用 `--all`，或按 `next` 翻页。多页可能跨越不同仿真时刻。按名查分布及继承是单条查询。
- 需要可检索的离线表时，先确认有 `members`、`getall`、`inheritance`，再用 `py browse_members.py 加工A --trace --out 加工A本次.html`。技能内的导出脚本同样支持 `--key-file`。选择新文件名，说明采集来源和时刻。HTML 可能包含方法源码，按项目要求保管。

## DataTable 范围与导出

确认已开放 `tableinfo`、`tableread`。用 `py agent_socket.py tableinfo 检验标准 --offset 0` 查宽高、列索引、继承和类型，按 next 翻页。列标题也可构成宽度，数据行可能为零。用 `py agent_socket.py tableread 检验标准 1 1 2 5` 从第 1 列第 1 行取 2 列 5 行。空格是 null，需与 0、false 和空字符串区分。公式格会拒绝读取。可用 `--frame` 和 `--frame-uuid` 检查类表。

需要完整标量数据时，用[表格交换工具](scripts/table_io.py)执行 `py table_io.py export 检验标准 --out 检验标准.json`，选择新的本机文件，保留列类型和空格。通过 `--key-file` 传模型目录密钥文件路径。多页读取期间若仿真运行，数据可能跨时刻。

## 仿真时钟和同一时刻的结果

扩展存在时用 `py agent_socket.py simstate` 核对 controllerUuid、运行与重置标志、simTime、end、variant 和实时倍率。用 `py agent_socket.py results 工位 出口` 取得同一回调里的 1 至 32 个对象状态。可加 `--target-uuids $id1 $id2` 固定身份。按对象实际提供的字段读 NumMU、StatNumIn、StatNumOut 和 StatWorkingPortion，字段缺失不能按 0 计算。使用[实验工具](scripts/run_experiment.py)预览，明确授权后按 `agentsocket-modeling` 执行。

## v2 身份和写入记录

除根和实例路径外，核对 `bridgeUuid` 和 `modelId`。后者从模型文件位置及桥接实例计算，另存到不同路径后会变。v2.0 需要固定工作文件时，在子命令前传 `--model-id $modelId`。先检查在线版本，旧版可能忽略未知参数。观察工具会比对可用的文件和控制器身份。检查 `changesAvailable` 再读 `py agent_socket.py changes --after 0`，按 `changeSeq`、请求编号与操作名查最近 50 次受理的写请求。首次从 0 开始，后续传上一次 `latest`。遇到 `truncated` 或 `cursorAhead` 时不能推断完整历史。不会记录用户的界面编辑。更早版本或仅更新分发方法时，以实际回读为准。

[批次工具](scripts/agent_batch.py)随附本地记录核对流程，[备份工具](scripts/spp_backup.py)只处理磁盘 SPP。操作步骤见 `agentsocket-modeling`，异常恢复见 `agentsocket-diagnostics`。

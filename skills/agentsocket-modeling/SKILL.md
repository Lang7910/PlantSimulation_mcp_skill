---
name: agentsocket-modeling
description: 在用户授权下用 Plant Simulation AgentSocket 修改实时模型中的实例、物料流连接、标量属性、DataTable、普通 Method 源码、控制绑定和自定义成员，以及在明确授权下控制仿真、复现实验、批量修改、备份和回退。用于实际建模和改后验证。修改类模板或从类库实例化时用 agentsocket-library。
metadata:
  agentsocket-version: "2.0"
---

# AgentSocket 模型修改

## 通过 AgentSocket MCP 操作

第一条在线请求使用 `ps_status`。用 `ps_help` 查参数，先用 `ps_query` 读目标。写入用 `ps_edit`，在外层传 `operation`、`root_uuid` 和 v2 的 `model_id`，在 `params` 里传对象的 `uuid` 及该命令参数。新建对象填父级 UUID，连接需两端 UUID。读回对象和修改值。若 `mcpReadOnly=true`，保持只读。

- `methodcheck`、`methodset` 可用外层 `source_text` 传已审阅的 SimTalk。只有本地客户端会把它暂存到模型同目录并核对摘要。不能传任意路径、令牌或用接口直接执行方法。更新前读取 revision 并校验候选方法的 valid。
- 批次直接传 `steps` 数组。MCP 提供组件级预检、提交、回退和变更查询。需要持久化回退凭据的工作用下面的 `agent_batch.py`，别把组件的请求摘要当成值日志。超时先按 `requestId` 和目标值复核。
- 下文使用 Python 客户端示范同一批组件操作。选择一个入口完成当前任务，遇到拒绝或回执不明时先诊断。

## 写前定位

- 在项目客户端目录先运行 `py agent_socket.py status`。也可用 `agentsocket-inspect` 随附客户端，在子命令前传 `--key-file` 指定模型目录内的密钥文件。只连接本机，不输出密钥。
- 核对 `ok`、`root`、`rootUuid`、`bridge`、`mode`、`canEdit`、`running` 和 `extensions`。普通写入须在用户授权范围内，菜单为“允许修改”、`canEdit=true`、`running=false`。由用户控制菜单，仿真中只允许明确授权的停止请求。连接、菜单或状态不满足时只给可核实的结果和待执行步骤，不接管窗口或修改快照。
- `.` 是接口所在的外层 Frame。先 `py agent_socket.py list .`，按 `next`、`total` 翻完有关层级，再 `py agent_socket.py inspect 加工A`。读 `object.uuid`、类型、来源、`fields.write` 和原值。已有同名项要核对用途，不能覆盖或重复创建。改一个实例时保留类和其他实例的设置。

## 按任务选一项

以下命令相互独立。用当前路径和查询所得 UUID 替换参数，每次检查 `ok` 后再继续。多步写入没有事务保护，可能触发模型原有的控制方法。

| 任务 | 操作和验证 |
| --- | --- |
| 新增对象 | 先核对父 Frame、同名项和位置。`py agent_socket.py create Buffer 暂存区 9 2 0 --parent .` 按米给三维坐标。基础 `create` 没有 `--uuid` 选项。用返回的 `object.uuid` 回查父级和新对象 |
| 修改属性 | `py agent_socket.py get 加工A ProcTime` → `py agent_socket.py set 加工A ProcTime 5 --uuid $stationId` → 同字段回读。常量时间用秒，不能用常数覆盖随机分布 |
| 连接 | 核对同层起点、终点及已有流向。`py agent_socket.py connect 加工A 暂存区 --uuid $stationId --to-uuid $bufferId`。回查 Connector 的 UUID、`from`、`to` |
| 改表格 | `py agent_socket.py cell 检验标准 1 2` → `py agent_socket.py setcell 检验标准 1 2 合格 --uuid $tableId` → 回读。先列后行，从 1 起，按列类型写入，跳过公式 |
| 删除 | 仅删除用户指定且已核对的单个目标。`py agent_socket.py delete 暂存区 --uuid $bufferId`。回查父列表和原 UUID。遇到有在制品、连接或非空 Frame 时停止，不扩大删除范围 |

基础创建类型为 Station、ParallelStation、Buffer、Store、Source、Drain、Frame、Variable、DataTable。字段以对象实际开放范围为准。CLI 会解析 JSON，数字形字符串可用 Python 客户端按字符串传入。根对象和 EventController 受保护。

## 自定义成员

逐项核实对应扩展存在并先查 `inspect.custom`。以下命令只适用于需要这些成员的场景。

- `py agent_socket.py addattr 加工A AS_TargetQty integer 12 --uuid $stationId`。上列六种物料流对象可新增 integer、real、boolean、string、time 标量。回读类型和初值。
- `py agent_socket.py addmethod 加工A AS_Remaining --uuid $stationId`。仅 Station 且已具有整数 `AS_TargetQty` 时支持此固定方法。用 `inspect` 检查定义，不执行方法。自定义源码或绑定控制不在该命令范围内。

结束时列出路径、UUID、原值、新值、回读结果和未完成项。超时、断线或 UUID 冲突先停止写入，按原身份核实是否已生效。支持错误历史时用请求 ID 和错误序号辅助定位，不能凭历史为空就重发。明确变更仅在内存中，由用户决定是否保存。

## 普通 Method 和控制槽

仅在对应扩展开放时使用。查询不会执行待检查的业务语句。源码修改和控制绑定会改变业务行为，先复核同层对象、调用约定、原值和用户授权。

1. 需要独立方法时用 `py agent_socket.py methodcreate 质量判定 3 2 0 --parent . --uuid $parentId`。用 `py agent_socket.py methodinfo 质量判定 --out 原文.simtalk` 备份到新文件，保留 `revision`、`inherited` 和 UUID。
2. 用 `py agent_socket.py methodcheck 质量判定 --file 候选.simtalk --uuid $methodId` 检查，省略文件则检查现状。要求 `valid=true`。仅支持 SimTalk 2.0 和常见单行签名。原生解析不能保证对象路径、类型和业务效果正确。
3. 按原版本写入 `py agent_socket.py methodset 质量判定 --file 候选.simtalk --uuid $methodId --revision $revision`。恢复继承用 `--inherit` 替换文件选项。客户端将临时 UTF-8 文件放到密钥同目录，必须与工作模型同目录。回读方法与继承状态。冲突先检查新正文。
4. `py agent_socket.py controlinfo 检测设备 ExitCtrl` 检查已有绑定。仅绑定同层普通无参、无返回值方法至 EntranceCtrl 或 ExitCtrl。空槽可用 `py agent_socket.py bind 检测设备 ExitCtrl 质量判定 --uuid $stationId --method-uuid $methodId --expected none`。替换时必须明确授权并传原方法 UUID。解除示例为 `py agent_socket.py unbind 检测设备 ExitCtrl --uuid $stationId --expected $methodId`。加 `--inherit` 恢复继承。核对绑定和实际流向，分开报告语法检查与运行验证。

## DataTable 批量写入

先 tableinfo 确认范围、类型、是否只读和继承关系。按列、行顺序使用 1 起点。支持 string、integer、real、time（秒）、boolean，null 清除对应值。结构编辑限制在无行索引和公式的简单表。写前备份，并核对实际表 UUID，类内操作还需 `--frame` 与 `--frame-uuid`。

- `py agent_socket.py tableformat 检验标准 --file 列定义.json --uuid $tableId` 只用于无数据行的表。文件是包含 name、type 的对象数组，列名非空且唯一。
- `py agent_socket.py tablewrite 检验标准 1 1 --file 数据.json --uuid $tableId --match $digest`。此处文件为矩形二维数组。digest 取自相同矩形的 tableread。单次最多 512 格且受帧长限制。
- `py agent_socket.py tableappend 检验标准 --file 数据.json --uuid $tableId --expected-height 4`。将 4 替换为当前行数，追加完整行。
- `py agent_socket.py tableinsert 检验标准 row 2 --uuid $tableId` 插入。列插入须加 `--column` 的 JSON 列定义。仅按用户明确目标用 `py agent_socket.py tabledelete 检验标准 column 2 --uuid $tableId` 删除，或用 `py agent_socket.py tableclear 检验标准 1 2 2 1 --uuid $tableId` 清空矩形。
- 对完整导出文件用 `py table_io.py import 新表 --uuid $tableId --file 检验标准.json` 先预览。核对后加 `--apply`，向非空同结构表追加另需 `--append`。多帧失败可能已写入部分数据，先回读再决定下一步。

## 运行实验

先按 `agentsocket-inspect` 查控制器和目标。只有任务授权运行时才可启停或改变配置，重置会清除在制品并触发已有控制，须明确授权。命令要在 `extensions` 中存在。写前核对 `rootUuid`、`controllerUuid`、`canControl` 和仿真状态，停止需 `status.canStop`。所有回执的 snapshot=before 表示请求前状态，必须再查实际时钟和结果。

- `py agent_socket.py simconfig --root-uuid $root --uuid $ec --end 60 --variant 1 --realtime false --if-state $state`。结束时间从零点算秒，变体只能在未初始化时设置。配置后重新读取 stateToken。
- `py agent_socket.py simstart --root-uuid $root --uuid $ec --if-state $configured` 启动或继续，需有未来的有限结束时间。不要隐式重置。
- `py agent_socket.py simstop --root-uuid $root --uuid $ec` 发出暂停，不执行结束控制。停止后核实时钟和是否仍在运行。
- `py agent_socket.py simreset --root-uuid $root --uuid $ec --confirm-reset --if-state $stopped` 仅在已停止时执行，重读初始化状态、时钟和随机数变体。
- 用 `agentsocket-inspect` 附带的 `py run_experiment.py 工位 出口 --end 60 --variant 1` 预览，获授权后追加 `--root-uuid $root --uuid $ec --apply --out 结果.json`。v2.0 可增加 `--model-id $modelId` 约束工作文件。可明确选择 `--reset`、`--fast`、`--timeout 30`、`--stop-on-timeout`。配置变化会保留，记录实验条件、目标 UUID、在制品与产出，不保存模型。

## 可逆批次

检查 `batchcheck`、`changes`、`batch`、`rollback` 和 `changesAvailable`。客户端与下列脚本在 `agentsocket-inspect/scripts` 内。连接模型时在子命令前加 `--key-file` 指向模型目录的本机密钥文件。先查各字段、对象 UUID、来源和类的影响范围。使用可信本机 JSON 文件，例如 `[{"op":"set","path":"工位","attr":"ProcTime","expect":6,"value":5}]`。时间为秒。

1. `py agent_batch.py preview --file plan.json` 在只读模式预览。核对每项的 UUID、类型、before、value、wasInherited、inherit。支持可逆标量 set 和已有非空标量 setcell。拒绝重复目标、非常量工时、只读或继承内容的表和公式。一次只选一个模型作用域或登记的 Frame 类，后者用 `--frame`、`--frame-uuid`。
2. 在明确授权范围内执行 `py agent_batch.py apply --file plan.json --root-uuid $root --match $preview --journal change.jsonl`。用上一步 match 并保留相同作用域。计划上限 256 步，按字节数及每组最多 16 步拆分，写前留存原值，每组回读。中断可能部分生效，不自动重试。
3. `py agent_batch.py review --journal change.jsonl` 对照实物。回退先用 `py agent_batch.py rollback --journal change.jsonl` 预览，仅在授权范围内追加 `--apply --match $reverse --out undo.jsonl`。重复核对原值和继承，冲突时停止。修改后保留原密钥和记录，记录含明文业务数据，不随模型分发。
4. 底层命令为 `py agent_socket.py batchcheck --file steps.json`、`py agent_socket.py batch --file pinned.json --root-uuid $root --match $digest`、`py agent_socket.py rollback --file inverse.json --root-uuid $root --match $reverseDigest`。底层摘要来自对应 batchcheck，与本机计划 match 分开。写入要逐步固定 UUID，逆向还需 expect、expectInherited、expectType 及单元格的 expectShape。优先用批次工具生成逆向步骤并留痕。新建、删除、连线、控制、方法和结构变更另行处理。
5. 对已保存的模型可用 `py spp_backup.py backup work.spp --out snapshot.spp`，`py spp_backup.py verify snapshot.spp`，`py spp_backup.py restore snapshot.spp --out recovered.spp`。保留同名校验清单，恢复到独立新文件。未保存的内存状态不在副本内。

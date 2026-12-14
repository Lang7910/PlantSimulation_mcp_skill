---
name: agentsocket-modeling
description: 在用户授权下用 Plant Simulation AgentSocket 修改实时模型中的实例、物料流连接、标量属性、DataTable 单元格和固定自定义成员。用于实际建模和改后验证。修改类模板或从类库实例化时用 agentsocket-library。
metadata:
  agentsocket-version: "1.4.1"
---

# AgentSocket 模型修改

## 写前定位

- 在项目客户端目录先运行 `py agent_socket.py status`。也可用 `agentsocket-inspect` 随附客户端，在子命令前传 `--key-file` 指定模型目录内的密钥文件。只连接本机，不输出密钥。
- 核对 `ok`、`root`、`rootUuid`、`bridge`、`mode`、`canEdit`、`running` 和 `extensions`。写入须在用户授权范围内，菜单为“允许修改”、`canEdit=true`、`running=false`。由用户控制菜单和仿真。连接、菜单或状态不满足时只给可核实的结果和待执行步骤，不接管窗口或修改快照。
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

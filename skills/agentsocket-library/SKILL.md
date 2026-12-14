---
name: agentsocket-library
description: 使用 Plant Simulation AgentSocket 浏览 Class Library、创建受管文件夹和派生类、在 Frame 类内建模与连线、把自定义类实例化到模型并验证继承。用于组件复用、类与实例影响范围判断。
metadata:
  agentsocket-version: "2.0"
---

# AgentSocket 类库与实例

使用 AgentSocket MCP 时先查 `ps_status`。用 `ps_query` 的 `liblist`、`framelist` 和 `frameinspect` 确认路径和 UUID。用 `ps_help` 核对命令参数，再按权限用 `ps_edit`，外层填 `root_uuid` 和 v2 的 `model_id`。在 `params` 内分别填 `frameUuid`、`classUuid`、`uuid` 等。类操作影响范围可能超过当前实例，写后核实继承和实例状态。

使用 Python 时在项目中先执行 `py agent_socket.py status`。也可用 `agentsocket-inspect` 的客户端，在子命令前用 `--key-file` 指向模型目录的密钥文件。只连接本机，不展示密钥。核对 `ok`、`root`、`rootUuid`、`bridge`、`mode`、`canEdit`、`running` 和每个拟用命令对应的 `extensions` 条目。

只查看类库可用只读模式。写操作还需用户已授权该作用域、菜单“允许修改”、`canEdit=true`、`running=false`。由用户控制菜单和仿真，不接管窗口，不改 PSFM。改某个实例时不要上移到类，改类时先查 `frameinspect` 的 `state.NumChildren` 和相关实例的继承来源。直接子项计数不能代表全部受影响对象。

## 区分三个根

| 操作 | `.` 的含义 | 定位方法 |
| --- | --- | --- |
| `liblist`、`libcreate` | Basis | 传绝对目录路径，如 `.工艺库`。父目录 UUID 在 `liblist` 回包顶层 |
| `frame*` | 指定 Frame 类本身 | 第一个位置参数是绝对类路径，内部路径相对于该类。类和内部对象分别校验 |
| `list`、`inspect`、`instantiate` 等模型命令 | AgentSocket 所在的外层 Frame | `instantiate` 的来源类使用绝对路径，目标父级按模型路径定位 |

## 选择必要的步骤

以下是独立示例。按用户任务替换名称和坐标。每步先读目标、原值和 UUID，检查重名及现有连接。列表按返回的 `next` 配合 `--offset` 翻到 `total`。每次写后检查 `ok` 并回读，再决定下一步。

1. **建库**。用 `py agent_socket.py liblist .` 取得 `$basisId`。Basis 下只可创建文件夹，如 `py agent_socket.py libcreate . Folder 工艺库 --uuid $basisId`。再查 `py agent_socket.py liblist .工艺库`，确认 `managed=true` 和 `$folderId`。目录登记在接口实例的 `ASLibraryFolders` 中，要求整条父链匹配。已有未登记的库只能浏览。
2. **建类**。用 `py agent_socket.py libcreate .工艺库 Frame 质检单元 --uuid $folderId`。同一命令可创建 Folder、Method、Variable、DataTable、Station、ParallelStation、Buffer、Store、Source、Drain。Method 只允许空白模板。回查类的 UUID、类型、路径和来源。
3. **查类内对象**。用 `py agent_socket.py framelist .工艺库.质检单元`、`py agent_socket.py frameinspect .工艺库.质检单元 .`。记下 `$frameId`。在类根创建时 `$parentId` 也等于该值，在内部 Frame 创建时取实际父级 UUID。
4. **按需建模**。下表中的 `$frame` 代表 `.工艺库.质检单元`。取实际类内对象 UUID，连接时同时核对两端。实例化还要从 `liblist` 获取来源类 UUID。

| 用途 | 命令 |
| --- | --- |
| 基础对象 | `py agent_socket.py framecreate $frame Station 检测设备 4 0 0 --frame-uuid $frameId --uuid $parentId` |
| 对外接口 | `py agent_socket.py framecreate $frame Interface 入口 0 0 0 --side Left --position 50 --frame-uuid $frameId --uuid $parentId`，位置为 0 到 100 |
| 类内放受管非 Frame 类 | `py agent_socket.py frameinstantiate $frame .工艺库.标准表 检验标准 2 3 0 --frame-uuid $frameId --uuid $parentId --class-uuid $tableClassId` |
| 属性 | `py agent_socket.py frameget $frame 检测设备 ProcTime`、`py agent_socket.py frameset $frame 检测设备 ProcTime 6 --frame-uuid $frameId --uuid $stationId` |
| 表格 | `py agent_socket.py framecell $frame 检验标准 1 1`、`py agent_socket.py framesetcell $frame 检验标准 1 1 说明 --frame-uuid $frameId --uuid $tableId` |
| 同层连线 | `py agent_socket.py frameconnect $frame 入口 检测设备 --frame-uuid $frameId --uuid $entryId --to-uuid $stationId` |
| 在模型中实例化 | `py agent_socket.py instantiate $frame 质检单元1 2 -11 0 --parent . --uuid $modelId --class-uuid $frameId`，此处 `$modelId` 来自模型的 `inspect .` |

## 验证

用 `framelist`、`frameget`、`framecell` 回读类。实例用 `py agent_socket.py list 质检单元1` 和 `py agent_socket.py get 质检单元1 Origin` 核对。若开放 `inheritance`，追踪具体属性的生效来源。分别说明结构、外部物流连接和业务控制是否已验证。

接口未开放删除类、删除类内对象、覆盖已有类、嵌套实例化自定义 Frame 或直接通过网络传入源码。多步操作不会自动撤销。遇到超时、冲突或部分成功，先按旧 UUID 和父列表查清已完成项。保留错误序号和方法位置，核对原请求是否触发已有构造控制后才决定下一步。报告内存变更与未验证的影响，由用户决定是否保存。

v1.5 起可在已登记的 Frame 类内部操作普通 Method 和入口、出口控制。按 `agentsocket-modeling` 的方法管理流程传 `--frame $frame --frame-uuid $frameId`，使用类内相对路径和类内对象 UUID。绑定后在类和至少一个实例分别查询 controlinfo 与 methodinfo。实例控制槽应指向该实例内的同层方法，不能只检查类上的路径。

## 实例外部连接和受管类批次

v2.0 起，确认 `portconnect` 已开放，用 `py agent_socket.py portconnect 来料 单元.入口 --uuid $feed --to-uuid $port --unit-uuid $unit --root-uuid $root` 连接普通对象和同层 Frame 实例内已接线的空闲接口。出口从接口指向同级下游对象。先查两端、所属实例和内部连接的方向与 UUID，写后核对 portUuid、unitUuid、outbound、Connector 和端口前后继。外层 Connector 可能只显示 Frame。

在同一个受管类内按 `agentsocket-modeling` 的预览和应用步骤加 `--frame $frame --frame-uuid $frameId`，目标使用类内路径。回退记录固定了类和桥接身份。先检查子实例的继承和本地覆盖，应用和回退后都要回读代表性实例。

# 把一个新项目接到 AgentSocket

在同一台电脑上使用 Plant Simulation 和 Python 3.10+。以下命令从仓库根目录运行。普通连接仅用 Python 标准库，可以把仓库留在固定位置，项目目录无需存放脚本。

只需要从已保存的 SPP 导出 PSFM 或在副本上跑实验时，直接使用 [plantsim-com](skills/plantsim-com/SKILL.md) 和装有 `pywin32` 的 Python。可以单独复制 `skills/plantsim-com` 到 Agent 的技能目录。此工作流无需下方的类库、密钥和 MCP 配置，也无法读取工作窗口中尚未保存的修改。

如项目的 `AGENTS.md` 只允许查看已保存的副本，先遵守项目约定，不主动发起在线查询。

## 先选对类库

- Plant Simulation 2404 使用 [2404 原生类库](components/AgentSocket.psobj)。
- Plant Simulation 16.0 使用 [16.0 原生类库](components/ps16/AgentSocket.psobj)。已在 16.0.14 上验证。其他补丁版如 16.0.4 请先在空模型试载。遇到“model version (2404) is higher”时检查选取的目录。不要在 16.0 上使用 2404 的升级方法。
- 两个包的文件名和接口版本相同，共用 Python 客户端。16.0 会返回 `platform="16.0"` 和 `identityMode="bridgeRegistry"`，并在实例的 `ASIds` 表中保存标识。只读查询也会登记新对象。请勿清空此表。首次登记后保存模型才能在重开后沿用标识。

## 第一次接入

1. 先把工作模型另存为本机固定路径的 `.spp`。在类库根节点 Basis 通过 **Load Object** 导入上面对应版本的 `AgentSocket.psobj`，确认得到 `.AgentSocket.AgentSocket`。已有同名类的模型应先备份、核对版本和升级方式，避免覆盖原类。
2. 从类库把 **一个** AgentSocket Frame 实例拖入要协作的根 Frame，例如 `.Models.Model`。这决定相对路径 `.` 的范围。保持类模板和实例的 Socket 关闭、菜单为只读，保存一次。工作模型已经带有类和实例时无需再次导入。
3. 把下面的路径改成自己的文件。初始化只在同目录创建缺失的 `.agentsocket.key`，已有密钥会保留。目录内多份模型共用这一文件。不同项目建议使用不同目录。

```powershell
$model = 'D:\Projects\Line A\models\Line.spp'
py .\setup_project.py $model
```

4. 由使用者打开 **实例** `.Models.Model.AgentSocket.Socket`，确认 TCP Server、端口 30012，勾选 **On** 并 **Apply**。保持只读即可查询，无需运行仿真。若模型阻止计算机访问，请在可信工作副本上确认 Socket 和同目录文件访问权限。
5. 在同一个 PowerShell 窗口检查连接。检查模式不会创建密钥。修改过端口时追加 `--port 端口号`，每个端口只启用一个实例。

```powershell
py .\setup_project.py $model --check
```

看到 `ok=true` 后，核对 `root`、`rootUuid`、`bridge`、`mode`、`canEdit`、`running` 和 `extensions`。v2 的检查还会用模型路径和实例 UUID 校验在线 `modelId`，防止连到另存的同 UUID 副本。请按 Plant Simulation 打开时使用的完整路径传入。`--model` 保留传入的绝对路径，并核对首次解析到的目标路径。两种拼写都要与在线桥接实例 UUID 一起计算摘要，任一匹配才能通过。若运行中盘符改指别处，先重新确认路径和实例。不要为了消除 `model_mismatch` 去掉校验。旧版缺少文件身份，改用下方的 `status` 手工确认实例。

## 日常使用

回到已接入的项目，只需确认目标实例 Socket 已开启，再读 `status`。项目可以只保留工作模型、本机密钥以及自己的项目文件。以下命令演示如何直接调用仓库里的客户端。

```powershell
$client = '.\skills\agentsocket-inspect\scripts\agent_socket.py'
$key = Join-Path (Split-Path -Parent $model) '.agentsocket.key'
py $client --key-file $key status
py $client --key-file $key list
py $client --key-file $key inspect EventController
py $client --key-file $key get EventController SimTime
```

- 多模型并行时用不同端口。v2 的后续命令可在子命令前加 `--model-id $id`，使用刚核实的身份。模型移动或另存后重新检查。
- 需要修改时由用户明确授权，停止仿真并在实例菜单切换到“允许修改”。先读取目标值和 UUID，提交后回读核实。发生超时先核实结果，避免重复写入。用户决定保存，建议先恢复只读、关闭实例 Socket 再保存。
- 客户端只连接 127.0.0.1。Plant Simulation 的服务端可能监听所有网卡。只在可信本机环境使用，禁止对外开放或转发端口。不要把密钥内容粘贴到聊天、命令行或配置中，也不要随仓库、模型或备份分发。
- 认证失败先核对所选文件夹、密钥路径和访问权限。不要自动重建密钥。旧版缺少扩展时按 [命令对照](skills/agentsocket-inspect/references/capabilities.md) 选择支持的操作。

## 可选的 MCP 接入

Agent 需要 MCP 工具时，在专用 Python 环境执行 `py -m pip install .` 一次。在仓库根打印这个项目的配置，终端中沿用前面的 `$model`。

```powershell
py .\setup_project.py $model --mcp-config
ps-mcp doctor --model "$model" --probe
```

只需要查询时给第一条命令追加 `--read-only`。配置命令不会写入客户端设置。把输出合并到支持此配置格式的 Agent 客户端，保证它可以找到该 Python 环境里的 `ps-mcp`。如修改了端口，两条命令均追加同样的 `--port 端口号`。MCP 使用同一个本机实例。按 [工具说明](README.md) 先用 `ps_status` 确认目标。

## 各个文件有什么用

| 文件 | 使用场景 |
| --- | --- |
| `AgentSocket.psobj` | 一次性导入的类库，保存进模型后即随工作模型保留 |
| `agent_socket.py` | 核心客户端，负责连接、请求、响应校验和命令行 |
| `browse_members.py` | 导出对象成员、属性和继承信息 |
| `watch_agent.py` | 只读观察请求错误、窗口和可选日志线索 |
| `table_io.py` | DataTable 数据导入、导出 |
| `run_experiment.py` | 仿真实验和结果核验 |
| `agent_batch.py` | 批量预览、修改、写入日志、复核和受控回退 |
| `spp_backup.py` | 对已经保存的 SPP 制作备份和恢复副本，无法捕获未保存的更改 |
| 发布包里的 `demo-AgentSocket.spp` 和三份 `.simtalk` | 独立演示或升级已有组件，用完整类库新建项目时可跳过 |

七个 Python 文件都在 [同一个脚本目录](skills/agentsocket-inspect/scripts/)。直接使用核心客户端可只取 `agent_socket.py`。需要其他工具时建议保留整个目录，部分工具会导入同目录模块。使用这些脚本时按各自的 `--help` 指定模型目录密钥路径，默认密钥位置在脚本旁。

## 给 Agent 配置技能

手动使用 Python 客户端无需安装 Skill。完整技能组采用英文，包括入口和 11 个专项技能。Agent 仍可用中文沟通。只需要部分技能时也可以在项目说明里指向对应的仓库文件。

以下 PowerShell 示例在仓库根目录运行，发现所有含 `SKILL.md` 的技能文件夹。首次执行仅预览。确认列表后将 `$apply` 改为 `$true` 并重新运行。默认新增缺少的技能，保留已安装版本。

从旧版升级时，先比较本地修改。按需将 `$update` 设为具体的名称数组，例如 `@('flowsimulation-core','simtalk-engineering','model-change-management')`。旧入口需要一并更新才能识别新的在线流程。脚本会在 `skill-backups` 下备份被替换的文件，保留本地其他文件。已有开发链接的环境请直接维护链接指向的仓库。

```powershell
$ErrorActionPreference = 'Stop'
$apply = $false
$update = @()
$homeDir = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$dest = Join-Path $homeDir 'skills'
$backup = Join-Path $homeDir ('skill-backups\plantsim-' + [guid]::NewGuid().ToString('N'))
$skills = Get-ChildItem -LiteralPath '.\skills' -Directory | Where-Object {
    Test-Path -LiteralPath (Join-Path $_.FullName 'SKILL.md') -PathType Leaf
}
foreach ($skill in $skills) {
    $name = $skill.Name
    $to = Join-Path $dest $name
    $exists = Test-Path -LiteralPath $to
    $action = if (!$exists) { 'Add' } elseif ($name -in $update) { 'Update' } else { 'Keep' }
    Write-Output "$action $name"
    if (!$apply -or $action -eq 'Keep') { continue }
    $files = Get-ChildItem -LiteralPath $skill.FullName -Recurse -File |
        Where-Object { $_.Extension -in '.md','.yaml','.py' }
    foreach ($file in $files) {
        $rel = $file.FullName.Substring($skill.FullName.Length + 1)
        $out = Join-Path $to $rel
        if (Test-Path -LiteralPath $out) {
            $old = Join-Path (Join-Path $backup $name) $rel
            $null = New-Item -ItemType Directory -Force -Path (Split-Path -Parent $old)
            Copy-Item -LiteralPath $out -Destination $old
        }
        $null = New-Item -ItemType Directory -Force -Path (Split-Path -Parent $out)
        Copy-Item -LiteralPath $file.FullName -Destination $out
    }
}
if (Test-Path -LiteralPath $backup) { Write-Output "Backup $backup" }
```

完成后重启或刷新对应的 Agent。仅维护组件和发布时才需要使用 `agentsocket-release`。安装技能不会更新已打开的模型。每个项目可使用 [项目模板](templates/project/README.md) 记录本机路径、端口、根 Frame 和授权规则。

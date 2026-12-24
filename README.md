# Plant Simulation · AgentSocket 与协作技能

在 Plant Simulation **已经打开的模型**内查询、建模和验证。默认走本机 AgentSocket。可直接使用 Python 客户端，也可让支持 MCP 的 Agent 通过同一实例工作。

[新项目接入指南](QUICKSTART.md) · [2404 类库](components/AgentSocket.psobj) · [16.0 类库](components/ps16/AgentSocket.psobj) · [命令与版本](skills/agentsocket-inspect/references/capabilities.md) · [项目模板](templates/project/README.md)

**从零建模，或修改可以先保存的模型**时，直接用 [plantsim-com](skills/plantsim-com/SKILL.md)。Agent 通过 COM 打开一个可见窗口，边搭边让你看，无需下方的在线接入步骤。

## 从一个工作模型开始

| 需要什么 | 做一次还是每次做 |
| --- | --- |
| Plant Simulation 2404 或 16.0.14，配合 Python 3.10+ | 准备环境时安装。直接连接仅使用 Python 标准库 |
| 按软件版本选择 [2404](components/AgentSocket.psobj) 或 [16.0](components/ps16/AgentSocket.psobj) | 每个新模型导入一次，把 `.AgentSocket.AgentSocket` 的一个实例放入目标 Frame 并保存 |
| `.agentsocket.key` | 每个模型目录初始化一次，已有文件保留。只保存在本机 |
| 实例里的 Socket 和菜单 | 使用时由用户启用 Socket。查询可保持只读，明确授权后才允许修改 |
| [技能](skills/) | 可选。每个 Agent 环境配置一次，项目可共享 |
| MCP 服务 | 可选。支持 MCP 的客户端可使用下方入口 |

先保存模型，在仓库根目录运行。将路径替换为实际工作文件。

```powershell
$model = 'D:\Projects\Line A\models\Line.spp'
py .\setup_project.py $model
# 用户现在开启实例 Socket，默认端口 30012
py .\setup_project.py $model --check
```

`--check` 先读状态，再对照 v2 的文件身份。检查 `root`、`rootUuid`、`bridge`、`mode`、`canEdit`、`running` 和 `extensions`。无需启动仿真。检查失败可参考 [故障诊断](skills/agentsocket-diagnostics/SKILL.md)。

### 直接用 Python

```powershell
$client = '.\skills\agentsocket-inspect\scripts\agent_socket.py'
$key = Join-Path (Split-Path -Parent $model) '.agentsocket.key'
py $client --key-file $key status
py $client --key-file $key list
py $client --key-file $key get EventController SimTime
```

七个 [Python 工具](skills/agentsocket-inspect/scripts/) 随技能维护。核心文件 `agent_socket.py` 可独立使用。其余脚本负责成员导出、错误观察、表格交换、实验、批次日志和已保存模型的备份。[文件用途和可选技能安装](QUICKSTART.md) 中有完整清单。

### 接入 MCP

若 Agent 支持通过 stdio 调用 MCP 服务，可在专用 Python 环境安装仓库包。MCP 包为 0.2.0，内含与技能一致的 AgentSocket v2.0 客户端。在线能力由实际模型决定。

```powershell
py -m pip install .
ps-mcp doctor --model "$model"
ps-mcp doctor --model "$model" --probe
py .\setup_project.py $model --mcp-config
```

最后一条命令打印当前项目的 MCP 配置，格式见 [配置示例](mcp_config.example.json)。需要仅开放查询时加 `--read-only`。把输出合并进支持此格式的客户端配置。若客户端找不到 `ps-mcp`，改用该 Python 环境的可执行文件完整路径。由客户端启动服务，标准输出专用于 JSON-RPC。

- `--model` 指定已保存的工作文件，用 v2 身份核对当前实例。它不会打开模型。已知实例还可用 `--model-id` 固定身份。
- `--model-dir` 只指定密钥目录，适合缺少文件身份的旧组件。省略两者时使用进程工作目录。目录模式需要人工核对目标。`--port` 默认为 30012，`--timeout` 默认为 5 秒。
- `--read-only` 从 MCP 隐藏写工具。普通模式也会逐次检查用户菜单、模型运行状态、目标身份和对应扩展。启动服务不会修改模型权限。连接失败没有 COM 回退。
- 在源码目录也可使用 `py run_server.py --model "$model"`。诊断命令 `doctor` 默认检查本机路径和密钥格式，加 `--probe` 才会发出在线状态请求。

| MCP 工具 | 用途 |
| --- | --- |
| `ps_status` | 第一条在线请求，返回模型身份、权限、时钟、可用扩展和文件核验标志 |
| `ps_help` | 查询本机命令目录。传 `operation` 查看指定命令的必填与可选参数 |
| `ps_query` | 查询属性、方法、继承、表格、错误和运行结果。调用例见下方 |
| `ps_edit` | 在授权范围内修改模型、管理类库、控制仿真和提交预检过的批次 |

给 `ps_query` 的参数示例

```json
{"operation":"get","params":{"path":"EventController","attr":"SimTime"}}
```

写入前先读目标和原值，填写 `ps_status` 返回的 `rootUuid` 和 v2 `modelId`，再按 `ps_help` 提供的参数操作。下面示例只说明传参结构，实际调用要换成查询所得身份。

```json
{
  "operation": "set",
  "root_uuid": "<rootUuid>",
  "model_id": "<modelId>",
  "params": {"path":"工位A","uuid":"<工位的 UUID>","attr":"Label","value":"已校验"}
}
```

修改后按 UUID 回读。回执不明时按 `requestId` 查 `changes` 并核对实物，避免重复写入。方法候选正文由 `source_text` 传给本机客户端暂存，只允许 `methodcheck`、`methodset`。批次可能部分生效，需要本地签名日志和回退计划时使用 `agent_batch.py`。保存、启停 Socket 和菜单由使用者控制。

## 技能与项目

[flowsimulation-core](skills/flowsimulation-core/SKILL.md) 负责入口和协作方式选择。完整安装覆盖 12 个英文技能，包含入口和 11 个专项技能。技能说明统一使用英文，Agent 仍可按用户语言交流。使用技能无需在项目里复制七个脚本。目录清单和本机安装步骤见 [接入指南](QUICKSTART.md)。

| 技能 | 工作内容 |
| --- | --- |
| [agentsocket-inspect](skills/agentsocket-inspect/SKILL.md) | 新项目接入、在线查询、成员与继承 |
| [agentsocket-modeling](skills/agentsocket-modeling/SKILL.md) | 实例、属性、方法、控制绑定、表格、实验与批次 |
| [agentsocket-library](skills/agentsocket-library/SKILL.md) | 类库文件夹、派生类、Frame 内建模与实例化 |
| [agentsocket-diagnostics](skills/agentsocket-diagnostics/SKILL.md) | 请求失败、未知结果、运行故障与弹窗线索 |
| [plantsim-com](skills/plantsim-com/SKILL.md) | 可见窗口中逐步建模、PSFM 导出、后台试验与结果对比 |
| [agentsocket-release](skills/agentsocket-release/SKILL.md) | 组件发布、客户端与技能同步，适合维护者 |

业务建模可按需配合 [变更管理](skills/model-change-management/SKILL.md)、[SimTalk](skills/simtalk-engineering/SKILL.md)、[物流流程](skills/logistics-process-modeling/SKILL.md)、[逻辑复核](skills/critical-logic-review/SKILL.md) 和 [TA 工作簿](skills/ta-workbook-filler/SKILL.md)。

项目模型、快照、图纸、输入文件与日志留在项目目录。`.psfm` 仅作已保存的只读证据。客户端只连 127.0.0.1，模型服务端可能监听多张网卡。仅在可信本机使用，不开放外网端口，不共享密钥。

## 用 Python 处理独立模型副本

准备可用的 Plant Simulation 许可、对应版本的 COM 注册和装有 `pywin32` 的 Python。Agent 读取 [plantsim-com](skills/plantsim-com/SKILL.md)，根据目标模型的对象路径、参数和统计口径编写临时脚本。无需导入 AgentSocket 类库，也无需运行 MCP。已有可用的 PSFM 时可直接只读检索。

可以这样交代任务。

- “新建一个 2404 模型，打开窗口让我看着，搭一条两工位加缓存的线，跑一小时给我产量。”
- “把这份 16.x 的 SPP 复制一份，用 2404 导出 PSFM，检查模型目录和指定方法，保留原文件。”
- “用已保存的模型副本，把工位加工时间从 5 秒改到 8 秒。每个变体各跑一对基线和改动方案，比较出口产量和在制品，给我 CSV。”

独立进程只看到已保存的输入，修改留在副本。边看边改的用法见 [共享窗口](skills/plantsim-com/references/shared-window.md)，后台脚本示例见 [Python 与 2404](skills/plantsim-com/references/python-2404.md)。

2404 新建模型时如果类库是空的，请在软件里打开 **Manage Class Library**，勾选对象后点 **Apply to New Models**，只需设置一次。

## 原 COM 项目的迁移

旧 COM MCP 作为兼容入口保留，供仍依赖既有工具名的客户端使用。能运行本地 Python 的 Agent 处理独立副本时优先使用 `plantsim-com`。

从旧版升级后，默认工具集已改变。需要继续在独立自动化会话里载入其他模型、调用旧版 COM 工具时，显式安装并指定 COM 后端。原有客户端可保留旧工具名并将启动参数改为 `["--backend","com"]`。该后端拥有独立的加载、保存和执行能力，仅用于受信任的独立工作，不用于定位用户正编辑的窗口。

```powershell
py -m pip install ".[com]"
ps-mcp doctor --backend com
ps-mcp --backend com
```

不要把旧版远程安装地址与未发布的本地版本混用。若用 `uvx`，可从已核验的本地仓库加载，例如 `uvx --from . ps-mcp --model "$model"`。

## 维护与验证

```powershell
py -m pip install -e ".[dev]"
py -m pytest -q
py -m compileall -q ps_mcp run_server.py setup_project.py
py skills/agentsocket-release/scripts/sync_skills.py --source "$source" --components components --check
```

`$source` 为独立的 AgentSocket 组件源码根目录。前面三项可在没有 Plant Simulation 的环境执行。测试使用临时模型路径和本机协议测试服务。

### 可选的 Plant Simulation 16.0 集成测试

16.0.14 使用独立的原生类库，和 2404 共用 v2.0 客户端。维护两个平台时，使用下列命令检查两个类库的摘要，并在已安装 16.0.14、pywin32 和本项目 MCP 依赖的环境中运行隔离测试。将 `$source` 指向可信的组件源码目录。测试只使用新进程中的临时模型。

```powershell
py skills/agentsocket-release/scripts/sync_skills.py --source "$source" --components components --plant16 --check
& "$source\tests\run.ps1" -Plant16 -Python (Get-Command python).Source -SkillRepository (Get-Location).Path
```

### 可选的 Plant Simulation 2404 集成测试

仅用于维护者，准备安装了本仓库依赖的 Python 环境和可信的组件发布目录。该目录应含同版的 `demo-AgentSocket.spp` 和 `AgentSocket.psobj`。在 Windows PowerShell 中运行以下命令。

```powershell
.\tests\integration\run_2404.ps1 -ReleaseDirectory "$source\AgentSocket-v2.0" -Python (Get-Command python).Source
```

测试脚本通过 COM 创建独立的 2404 测试进程，核实进程身份，再加载发布样例的临时副本。脚本单独导入仓库类库、使用临时端口，让 MCP 客户端通过 stdio 检查全部 61 个命令，包括只读拒写、另存副本身份冲突、仿真启停、60 秒产出与回退。原样例和用户窗口保持原样。日常使用 AgentSocket 无需运行此测试。

## English quick start

Import [the AgentSocket class folder](components/AgentSocket.psobj) into the open model, place a single instance in the target Frame, and save the model locally. Run `python setup_project.py "model.spp"` once per directory. Enable the instance Socket and run the same command with `--check`. Direct Python access uses the standard library. The optional MCP adapter uses `ps-mcp --model "model.spp"` with `ps_status`, `ps_help`, `ps_query` and `ps_edit`. Use `--read-only` to omit write access. Explicit `--backend com` retains the separate automation workflow.

## Disclaimer

This project is not an official Siemens Plant Simulation product and is not affiliated with or endorsed by Siemens. It is a third-party project created by Lang. [Author profile](https://x.com/Lang0197).

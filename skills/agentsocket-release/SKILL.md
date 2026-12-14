---
name: agentsocket-release
description: 维护或升级 Plant Simulation AgentSocket 组件、客户端和 AgentSocket 技能组。在新增命令、变更权限、打包发布、核对客户端与 SimTalk 能力或同步技能版本时使用。
metadata:
  agentsocket-version: "2.0"
---

# AgentSocket 版本维护

维护同一组稳定的技能名。一次发布同步下列两处源码，分别检查组件行为和技能说明。只有技能文档或同步工具变化时，执行技能仓库校验即可。

## 组件项目

- 读项目规则、README、交接和变更记录。若涉及当前模型，先 `py agent_socket.py status`，核对 `root`、`rootUuid`、`bridge`、`mode`、`canEdit`、`running`、`extensions`。本机在线能力与开发版本分别记录。用户管理菜单、Socket 和保存，不能借升级接管其窗口。
- 在 `simtalk/` 维护模块，核对 ASDispatch 的操作分支、权限和 `status.extensions`，同步客户端参数、错误返回及测试。读操作不能执行用户方法、抽取分布样本或扩大写权限。方法语法检查须确保业务代码不可达，测试错误版本、加密、临时文件摘要和相对绑定。变更写能力时覆盖只读、运行中、UUID 冲突、越界和写后回读。
- 组件有变化时，在项目中创建空输出目录，执行 `.\build.ps1 -OutputDirectory $out` 和 `.\tests\run.ps1 -ModelDirectory $out`，核对隔离测试结果、全新组件和三方法升级路径。保留输入快照与旧版交付件。密钥留在本机，不能随组件和技能分发。
- 根据发布清单区分旧版单方法与 v1.4.1 起的三方法升级。后者在实例 Socket 关闭时由用户更新类上的 ASOnError、ASDispatch、AgentSocketCallback。ASDispatch 使用完整的 `ASDispatch-standalone.simtalk`。保留 ASHandle 的局部错误处理器。模块源码依赖配套方法。用户应用后核对 `extensions` 和 `historyAvailable`。新项目可用发布的 `AgentSocket.psobj`。
- 同步 ASDispatch 回包版本、README 顶部的 `## vX.Y` 或 `## vX.Y.Z` 标题、变更记录与交接。验证 `py tests/test_watch_agent.py` 和隔离故障用例。明确请求错误、外部仿真错误和可见弹窗的观测范围。

## 技能仓库

以 PlantSimulation_mcp_skill 仓库根为工作目录，`$source` 指向可信 AgentSocket 项目根。用仓库中的 [同步工具](scripts/sync_skills.py)，不要改用户已安装的个人副本。

1. 先运行 `py skills/agentsocket-release/scripts/sync_skills.py --source $source --check`。此操作只检查本地文件，不连接模型。新增、删除或改变读写性质的命令要先核对协议和权限，调整脚本的 `GROUPS`。保留历史首次提供版本，不能仅按当前协议号推断支持范围。
2. 按变更更新对应正文、参数示例和测试。`agentsocket-inspect` 负责连接和实时查询，`agentsocket-modeling` 负责模型写入，`agentsocket-library` 负责派生、类内建模与实例化，`agentsocket-diagnostics` 负责错误与恢复。只记录已实现能力。相同命令的语义、权限及回包结构变化也要复核。
3. 检查客户端源码可分发后，运行 `py skills/agentsocket-release/scripts/sync_skills.py --source $source --update`。它刷新五份版本元数据、命令对照表及 `agent_socket.py`、`browse_members.py`、`watch_agent.py`、`table_io.py`、`run_experiment.py`、`agent_batch.py`、`spp_backup.py`，保留手写正文。审阅差异，再运行 `--check`。
4. 运行 `py -m pytest -q` 及技能验证器，核对命令示例能被客户端解析。按变更场景验证真实返回或隔离测试，包括旧版缺少扩展时的处理。报告源码版本、在线能力、验证情况与待升级项。技能仓库更新不会替换已打开的模型或已安装的技能。

## 通用类库

仓库根目录的 `components` 单独提供可导入的 AgentSocket 类库。组件正式发布后，核对发布目录和隔离导入测试，再执行 `py skills/agentsocket-release/scripts/sync_skills.py --source $source --components components --check`。若需同步，改用 `--update`，复查差异并再次检查。只取版本目录的 `AgentSocket.psobj` 及其版本、摘要信息。人工确认导出的文件夹仅含通用类库，不能含项目数据、密钥或运行记录。不要从项目根目录拿旧的同名文件。技能单独安装时不附带类库。

## MCP 回归

同步协议变更时对应检查仓库内 `ps_mcp/operations.py` 的读写分组、字段和 `ps_mcp/tools/agentsocket.py` 的前置检查。验证 CLI 参数与 MCP 参数差异、只读能力、老版本缺少扩展、超时和无回执。保持默认入口只连接用户指定的 AgentSocket。验证独立安装和源码运行都加载同一份受审客户端。只有显式选择旧版 COM 才注册原有工具。

在装有 Plant Simulation 2404 的测试机上，可按仓库 README 运行 `tests/integration/run_2404.ps1`。仅使用可信的匹配发布包。脚本单独创建私有测试进程和副本，导入仓库中的类库，核对身份、权限、每个命令和 60 秒产出。新增命令时给 `tests/integration/check_live.py` 加入可验证的场景。默认单元测试不连接用户模型。

## v2 回归要点

验证批次的权限与每步身份、同值异继承、过期摘要、错误序号、延迟观察器、断线、回执丢失和回退中断。比较完整部署与三方法升级中实际继承的程序全文。以已保存模型生成独立备份并重开恢复副本。技能脚本不附带模型、身份文件、计划值、运行日志或变更记录。核对已生成的命令对照表和所有随附脚本。

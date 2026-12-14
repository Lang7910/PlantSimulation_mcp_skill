# 用 Python 直接驱动 Plant Simulation 2404

按需把第一段和任务对应的代码放进同一份临时 Python 脚本。使用 Python 3.10+ 和 `pywin32`，可在项目虚拟环境里执行 `python -m pip install pywin32`。示例测试环境为 Windows、Python 3.12 和 Plant Simulation 2404。其他版本先核对注册信息与本机帮助，尤其是进程身份和导出方法。

## 独立进程和新副本

传入可信的源文件 `Path` 和尚不存在的输出目录 `Path`。示例适用于不需外部文件的模型。存在外部数据时先准备好相对目录结构，确认自动加载行为。记录 `fingerprint(source)`，完成后复核。加载前无法核实进程归属时，不向该对象发送修改或退出命令。

```python
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from shutil import copyfile

from win32com.client import DispatchEx
from win32process import EnumProcesses


def fingerprint(path: Path):
    digest = sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


@contextmanager
def isolated(source: Path, run_dir: Path):
    source = source.resolve(strict=True)
    if source.suffix.lower() != ".spp" or not source.is_file():
        raise ValueError("请选择可信、已保存的 SPP")
    run_dir = run_dir.resolve()
    run_dir.mkdir(parents=True, exist_ok=False)
    work = run_dir / source.name
    digest = fingerprint(source)
    copyfile(source, work)
    if fingerprint(work) != digest:
        raise RuntimeError("副本与源文件不一致")
    previous = set(EnumProcesses())
    ps = DispatchEx("Tecnomatix.PlantSimulation.RemoteControl.24.4")
    pid = int(ps.GetCurrentProcessId())
    if pid <= 0 or pid in previous or pid not in EnumProcesses():
        raise RuntimeError("未确认独立进程，不调用 LoadModel 或 Quit")
    try:
        ps.SetNoMessageBox(1)
        ps.SetVisible(False)
        ps.LoadModel(str(work))
        opened = Path(ps.ExecuteSimTalk("-> string;return modelFile"))
        if not opened.samefile(work) or ps.HasSimulationError():
            raise RuntimeError("模型路径不一致或加载报错")
        if ps.IsSimulationRunning():
            raise RuntimeError("副本加载后已在运行，检查自动启动设置")
        yield ps
    finally:
        ps.Quit()
```

## 导出 PSFM

例如 `snapshot = export_snapshot(Path("input.spp"), Path("runs/export-01"))`。将目标路径作为参数传给 SimTalk。2404 实测可直接调用 `saveFolderModel`，不要假设其返回布尔值。

```python
def export_snapshot(source: Path, out: Path):
    snapshot = out.resolve() / "review.psfm"
    with isolated(source, out) as ps:
        if snapshot.exists():
            raise FileExistsError(snapshot)
        ps.ExecuteSimTalk("param destPath: string;saveFolderModel(destPath)", str(snapshot))
        if ps.HasSimulationError():
            raise RuntimeError("导出时模型报错")
    info = snapshot / "$ModelInfo.yaml"
    if not snapshot.is_dir() or not info.is_file():
        raise RuntimeError("未生成可识别的 PSFM 目录")
    if "ApplicationVersion:" not in info.read_text(encoding="utf-8-sig"):
        raise RuntimeError("缺少导出版本信息")
    if not any(p.is_file() and p.stat().st_size for p in snapshot.glob("*/*.yaml")):
        raise RuntimeError("没有找到对象 YAML")
    return snapshot
```

以上检查只验证基本格式。再读取任务涉及的对象 YAML 或方法，确认内容和路径。实测用 2404 打开 Siemens 16 系列安装示例的副本生成了包含对象 YAML 的目录。同一环境下 `SaveModel("...psfm")` 产生的是单个二进制文件。

## 从零运行到指定时钟

此例假设单个目标控制器，时间单位为秒，模型应从零运行到指定终点。按模型选择统计预热与结束条件。用 `prepare` 在复位后设置本轮参数。轮询超时只覆盖能正常返回的 COM 调用。批量任务如需限制整个执行时间，使用外层进程监控，单独报告卡住的调用和已核实的 PID。切勿按进程名批量关闭窗口。

```python
from math import isclose
from time import monotonic, sleep


def run_to_end(ps, ec: str, variant: int, end_s: float, timeout_s: float, prepare=None):
    if end_s <= 0 or timeout_s <= 0 or ps.IsSimulationRunning():
        raise ValueError("检查时长、超时和初始停止状态")
    ps.ResetSimulation(ec)
    if ps.HasSimulationError() or float(ps.GetValue(ec + ".SimTime")) != 0:
        raise RuntimeError("复位失败或模型未从零开始")
    ps.SetValue(ec + ".RandomNumbersVariant", variant)
    ps.SetValue(ec + ".End", float(end_s))
    if int(ps.GetValue(ec + ".RandomNumbersVariant")) != variant:
        raise RuntimeError("随机变体回读不符")
    if not isclose(float(ps.GetValue(ec + ".End")), end_s):
        raise RuntimeError("终点回读不符")
    if prepare is not None:
        prepare(ps)
    if ps.HasSimulationError():
        raise RuntimeError("模型设置报错")
    deadline = monotonic() + timeout_s
    ps.StartSimulation(ec)
    while ps.IsSimulationRunning():
        if ps.HasSimulationError():
            raise RuntimeError("运行时模型报错")
        if monotonic() >= deadline:
            ps.StopSimulation()
            raise TimeoutError("仿真超时")
        sleep(0.05)
    actual = float(ps.GetValue(ec + ".SimTime"))
    if ps.HasSimulationError() or not isclose(actual, end_s, rel_tol=0, abs_tol=1e-6):
        raise RuntimeError(f"仿真未正常到达终点，实际时钟 {actual}")
    if int(ps.GetValue(ec + ".RandomNumbersVariant")) != variant:
        raise RuntimeError("运行中变体已改变")
    return actual
```

## 读取对比结果

下面的测试线用常量加工时间，工位为 `.Models.Model.Work`，出口为 `.Models.Model.Outlet`。请替换为项目的实际路径和统计口径。若加工时间为分布，应核对分布及参数，避免将一次采样当成配置值。

```python
def measure(source: Path, out: Path, cycle_s: float | None = None):
    ec = ".Models.Model.EventController"
    station = ".Models.Model.Work.ProcTime"

    def setup(ps):
        if cycle_s is None:
            return
        ps.SetValue(station, float(cycle_s))
        if not isclose(float(ps.GetValue(station)), cycle_s):
            raise RuntimeError("加工时间回读不符")

    with isolated(source, out) as ps:
        before = float(ps.GetValue(station))
        expected = before if cycle_s is None else cycle_s
        actual = run_to_end(ps, ec, 1, 60.0, 30.0, setup)
        if not isclose(float(ps.GetValue(station)), expected):
            raise RuntimeError("加工时间在运行中改变")
        return expected, actual, int(ps.GetValue(".Models.Model.Outlet.StatNumIn"))
```

对同一份测试线基线依次调用 `measure(source, Path("runs/A"))`、`measure(source, Path("runs/B"), 8.0)` 和 `measure(source, Path("runs/A-repeat"))`，每次返回加工时间、实际终点和出口累计进入数。遇到异常把该轮记为失败，保留阶段和错误信息。只有满足统计口径的完整轮次才参与计算。

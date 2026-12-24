# Background runs with Plant Simulation 2404

Use these examples for unattended work on copies. For a window the user can watch, see [the shared window guide](shared-window.md).

Combine the first block with the blocks needed for the task in a temporary Python script. Use Python 3.10+ with `pywin32`. Install it in the project environment with `python -m pip install pywin32` if needed. Tested on Windows with Python 3.12 and Plant Simulation 2404. For other releases confirm COM registration and local help, especially process ownership and export methods.

## Open a copy in a private process

Pass a trusted SPP `Path` and a fresh output directory `Path`. The example assumes no external dependencies. For linked inputs prepare the relative file layout first and review startup behavior. Record `fingerprint(source)` before the task and verify it afterwards. If the process cannot be identified, leave it untouched.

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
        raise ValueError("Choose a trusted saved SPP")
    run_dir = run_dir.resolve()
    run_dir.mkdir(parents=True, exist_ok=False)
    work = run_dir / source.name
    digest = fingerprint(source)
    copyfile(source, work)
    if fingerprint(work) != digest:
        raise RuntimeError("Copy differs from source")
    previous = set(EnumProcesses())
    ps = DispatchEx("Tecnomatix.PlantSimulation.RemoteControl.24.4")
    pid = int(ps.GetCurrentProcessId())
    if pid <= 0 or pid in previous or pid not in EnumProcesses():
        raise RuntimeError("Cannot verify process ownership. Skipping LoadModel and Quit.")
    try:
        ps.SetNoMessageBox(1)
        ps.SetStopSimulationOnError(True)  # Otherwise HasSimulationError can stay false after a Method fails.
        ps.SetVisible(False)
        ps.LoadModel(str(work))
        opened = Path(ps.ExecuteSimTalk("-> string;return modelFile"))
        if not opened.samefile(work) or ps.HasSimulationError():
            raise RuntimeError("Unexpected model path or load failure")
        if ps.IsSimulationRunning():
            raise RuntimeError("Model started on load. Check startup behavior.")
        yield ps
    finally:
        ps.Quit()
```

## Export a PSFM directory

Call `snapshot = export_snapshot(Path("input.spp"), Path("runs/export-01"))`. Pass the output path as an argument to SimTalk. Call `saveFolderModel` as a statement. Avoid assuming a Boolean return value.

```python
def export_snapshot(source: Path, out: Path):
    snapshot = out.resolve() / "review.psfm"
    with isolated(source, out) as ps:
        if snapshot.exists():
            raise FileExistsError(snapshot)
        ps.ExecuteSimTalk("param destPath: string;saveFolderModel(destPath)", str(snapshot))
        if ps.HasSimulationError():
            raise RuntimeError("Model error during export")
    info = snapshot / "$ModelInfo.yaml"
    if not snapshot.is_dir() or not info.is_file():
        raise RuntimeError("No recognizable PSFM directory")
    if "ApplicationVersion:" not in info.read_text(encoding="utf-8-sig"):
        raise RuntimeError("Missing application version")
    if not any(p.is_file() and p.stat().st_size for p in snapshot.glob("*/*.yaml")):
        raise RuntimeError("Missing object YAML")
    return snapshot
```

These checks verify the basic format only. Read the specific objects or Methods the task requires. In a local test, 2404 produced a folder of object YAML from a copy of a Siemens 16 example. In the same environment, `SaveModel("...psfm")` produced a single binary file.

## Run from zero to a fixed end time

Use this example for one controller with a zero start and a fixed end in seconds. Adapt warm-up and stop conditions to the model. Use `prepare` to configure each case after reset. The polling timeout works only while COM calls return. For a hard wall-clock limit, supervise the worker externally and report blocked calls with the verified PID. Never close processes by name.

```python
from math import isclose
from time import monotonic, sleep


def run_to_end(ps, ec: str, variant: int, end_s: float, timeout_s: float, prepare=None):
    if end_s <= 0 or timeout_s <= 0 or ps.IsSimulationRunning():
        raise ValueError("Check duration, timeout and initial stopped state")
    ps.ResetSimulation(ec)
    if ps.HasSimulationError() or float(ps.GetValue(ec + ".SimTime")) != 0:
        raise RuntimeError("Reset failed or clock did not start at zero")
    ps.SetValue(ec + ".RandomNumbersVariant", variant)
    ps.SetValue(ec + ".End", float(end_s))
    if int(ps.GetValue(ec + ".RandomNumbersVariant")) != variant:
        raise RuntimeError("Unexpected random-number variant")
    if not isclose(float(ps.GetValue(ec + ".End")), end_s):
        raise RuntimeError("Unexpected end time")
    if prepare is not None:
        prepare(ps)
    if ps.HasSimulationError():
        raise RuntimeError("Model configuration failed")
    deadline = monotonic() + timeout_s
    ps.StartSimulation(ec)
    while ps.IsSimulationRunning():
        if ps.HasSimulationError():
            raise RuntimeError("Simulation reported an error")
        if monotonic() >= deadline:
            ps.StopSimulation()
            raise TimeoutError("Simulation timed out")
        sleep(0.05)
    actual = float(ps.GetValue(ec + ".SimTime"))
    if ps.HasSimulationError() or not isclose(actual, end_s, rel_tol=0, abs_tol=1e-6):
        raise RuntimeError(f"Simulation failed to reach the end. Actual time {actual}")
    if int(ps.GetValue(ec + ".RandomNumbersVariant")) != variant:
        raise RuntimeError("Variant changed during run")
    return actual
```

## Measure and compare cases

The example assumes a constant processing time on `.Models.Model.Work` and a drain at `.Models.Model.Outlet`. Substitute verified paths and metrics. For a distributed time inspect its type and parameters without treating a sample as configuration.

```python
def measure(source: Path, out: Path, cycle_s: float | None = None):
    ec = ".Models.Model.EventController"
    station = ".Models.Model.Work.ProcTime"

    def setup(ps):
        if cycle_s is None:
            return
        ps.SetValue(station, float(cycle_s))
        if not isclose(float(ps.GetValue(station)), cycle_s):
            raise RuntimeError("Unexpected processing time")

    with isolated(source, out) as ps:
        before = float(ps.GetValue(station))
        expected = before if cycle_s is None else cycle_s
        actual = run_to_end(ps, ec, 1, 60.0, 30.0, setup)
        if not isclose(float(ps.GetValue(station)), expected):
            raise RuntimeError("Processing time changed during run")
        return expected, actual, int(ps.GetValue(".Models.Model.Outlet.StatNumIn"))
```

Run `measure(source, Path("runs/A"))`, `measure(source, Path("runs/B"), 8.0)` and `measure(source, Path("runs/A-repeat"))` from a single saved line. Each result contains processing time, actual final clock and cumulative arrivals at the drain. Record failures separately with the failing stage and message. Compare only complete cases with compatible statistics.

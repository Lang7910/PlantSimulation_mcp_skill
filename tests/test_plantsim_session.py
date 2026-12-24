"""Session helper checks that need no Plant Simulation or pywin32."""

import importlib.util
import json
import re
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "plantsim-com"
spec = importlib.util.spec_from_file_location("plantsim_session", SKILL / "scripts" / "plantsim_session.py")
session = importlib.util.module_from_spec(spec)
spec.loader.exec_module(session)
session.Worker.poll = 0.05


class ComError(Exception):
    """Same argument layout as pythoncom.com_error."""


class FakePlant:
    def __init__(self):
        self.calls, self.open, self.values = [], True, {}

    def ExecuteSimTalk(self, script, *args):
        self.calls.append((script, *args))
        if "broken(" in script:
            raise ComError(-1, "failed", (0, "IRemoteControl", "The source code contains syntax errors.", None, 0, 0), None)
        if ".derive(f" in script:
            return args[1] + "." + re.search(r'derive\(f, "(\w+)"\)', script).group(1)
        return args[1] if "m.Program := s" in script else True

    def SaveModel(self, path):
        Path(path).write_bytes(b"model")

    def Quit(self):
        self.open = False


@pytest.fixture
def live(tmp_path):
    plant = FakePlant()
    worker = session.Worker(plant, 42, tmp_path, lambda pid: plant.open, lambda pid: None, {"model": "m.spp"})
    thread = threading.Thread(target=worker.serve, daemon=True)
    thread.start()
    limit = time.monotonic() + 5
    while not (tmp_path / session.INFO).exists() and time.monotonic() < limit:
        time.sleep(0.01)
    yield tmp_path, plant, thread
    plant.open = False
    thread.join(5)


def run(folder, code, timeout=5):
    return session.ask(folder, {"op": "run", "code": code}, timeout)


def test_guard_never_lets_candidate_source_run():
    for source in ("print 1", "-> string\nreturn s", "param byref a: string, b, c: integer -> boolean; print a", "-- note\nparam o: object\n@.move", ""):
        lines = session.guarded(source).split("\n")
        assert lines[:2] == ["-> any", "return true"]
        assert not any(re.match(r"\s*(param\b|->)", line) for line in lines[2:])
    text = session.guarded("param byref a: string, b, c: integer -> boolean; print a")
    assert "var a: string\nvar b, c: integer\n print a" in text


def test_steps_share_state_and_leave_a_record(live):
    folder, plant, _ = live
    assert run(folder, "M = '.Models.Model'\nprint(add('.MaterialFlow.Station', M, '工位', 10, 20))")["output"] == ".Models.Model.工位\n"
    assert run(folder, "print(M)")["output"] == ".Models.Model\n"
    assert "工位" in (folder / "step-0001.py").read_text(encoding="utf-8")
    assert json.loads((folder / "step-0002.json").read_text(encoding="utf-8"))["ok"]
    assert "o.XPos := 10" in plant.calls[0][0]


def test_failures_name_the_step_line_and_keep_the_session(live):
    folder, plant, _ = live
    result = run(folder, "x = 1\nput_method('.Models.Model.M', 'broken(')")
    assert not result["ok"]
    assert "syntax errors" in result["error"] and "step line 2" in result["error"]
    assert not any("m.Program := s" in call[0] for call in plant.calls)
    assert "step line 1" in run(folder, "if then")["error"]
    assert "two arguments" in run(folder, "e('x', 1, 2, 3)")["error"]
    assert "valid object name" in run(folder, "add('.A', '.B', 'x\"); y(\"')")["error"]
    assert run(folder, "print(x)")["output"] == "1\n"


def test_put_method_names_the_method_with_broken_source(live):
    folder, _, _ = live
    assert ".Models.Model.Route: " in run(folder, "put_method('.Models.Model.Route', 'broken(')")["error"]


def test_only_message_boxes_of_this_process_are_reported(monkeypatch):
    windows = {  # handle: (class, pid, children)
        1: ("#32770", 42, [("Static", ""), ("Static", "The observer method does not exist."), ("Button", "OK")]),
        2: ("#32770", 42, [("Static", "Processing time:"), ("Edit", "60"), ("Button", "OK")]),
        3: ("#32770", 7, [("Static", "Another process"), ("Button", "OK")]),
        4: ("#32770", 42, [("Static", "Save changes?"), ("Button", "Yes"), ("Button", "No")]),
        5: ("Afx", 42, [("Static", "Main window")]),
    }
    closed = []
    gui = SimpleNamespace(
        EnumWindows=lambda visit, extra: [visit(w, extra) for w in windows],
        EnumChildWindows=lambda w, visit, extra: [visit((w, i), extra) for i in range(len(windows[w][2]))],
        IsWindowVisible=lambda w: True,
        GetClassName=lambda w: windows[w[0]][2][w[1]][0] if isinstance(w, tuple) else windows[w][0],
        GetWindowText=lambda w: windows[w[0]][2][w[1]][1],
        PostMessage=lambda w, *args: closed.append(w),
    )
    monkeypatch.setitem(sys.modules, "win32gui", gui)
    monkeypatch.setitem(sys.modules, "win32con", SimpleNamespace(WM_CLOSE=16))
    monkeypatch.setitem(sys.modules, "win32process", SimpleNamespace(GetWindowThreadProcessId=lambda w: (0, windows[w][1])))
    assert session.dialogs(42) == ["The observer method does not exist.", "Save changes?"]
    assert closed == []
    session.dialogs(42, close=True)
    assert closed == [1]


def test_simulate_stops_at_a_message_box(tmp_path, monkeypatch):
    plant = FakePlant()
    state = {"running": False}
    plant.ResetSimulation = lambda path: None
    plant.SetValue = lambda path, value: None
    plant.StartSimulation = lambda path, fast: state.update(running=True)
    plant.StopSimulation = lambda: state.update(running=False)
    plant.IsSimulationRunning = lambda: state["running"]
    plant.GetValue = lambda path: 3600.0
    plant.HasSimulationError = lambda: False
    monkeypatch.setattr(session, "dialogs", lambda pid, close=False: ["No such Method"])
    result = session.Tools(plant, tmp_path, 42).simulate(".EC", 3600)
    assert not result["completed"] and result["failed"] and not result["timed_out"]
    assert result["errors"] == ["No such Method"] and not state["running"]


def test_long_step_is_not_resent_and_status_still_answers(live):
    folder, _, _ = live
    assert "Do not resend" in run(folder, "time.sleep(1); print('late')", 0.2)["error"]
    assert session.ask(folder, {"op": "status"}, 5)["busy"] == "step-0001"
    assert "Busy" in run(folder, "print(2)")["error"]
    limit = time.monotonic() + 5
    while not (folder / "step-0001.json").exists() and time.monotonic() < limit:
        time.sleep(0.02)
    assert json.loads((folder / "step-0001.json").read_text(encoding="utf-8"))["output"] == "late\n"


def test_stop_saves_first_and_never_overwrites(live):
    folder, plant, thread = live
    taken, target = folder / "taken.spp", folder / "result.spp"
    taken.write_bytes(b"keep")
    stop = {"op": "stop", "leave_open": False}
    assert not session.ask(folder, {**stop, "save": str(taken)}, 5)["ok"]
    assert plant.open and taken.read_bytes() == b"keep"
    assert session.ask(folder, {**stop, "save": str(target)}, 5)["window"] == "closed"
    thread.join(5)
    assert target.is_file() and not (folder / session.INFO).exists()
    assert not run(folder, "print(1)")["ok"]


def test_leave_open_does_not_quit(live):
    folder, plant, thread = live
    assert session.ask(folder, {"op": "stop", "save": None, "leave_open": True}, 5)["ok"]
    thread.join(5)
    assert plant.open


def test_window_closed_by_user_ends_the_session(live):
    folder, plant, thread = live
    plant.open = False
    thread.join(5)
    assert not thread.is_alive() and not (folder / session.INFO).exists()


def test_guide_examples_compile_and_names_exist(tmp_path):
    text = (SKILL / "references" / "shared-window.md").read_text(encoding="utf-8")
    for block in re.findall(r"```python\n(.*?)\n```", text, re.S):
        compile(block, "guide", "exec")
    documented = set(re.findall(r"^\| `(\w+)", text, re.M)) | {"time"}
    available = session.Worker(FakePlant(), 1, tmp_path, None, None, {}).space
    assert documented == set(available)

"""Keep one private Plant Simulation COM process open across separate agent commands.

Windows, Python 3.10+ and pywin32. A background worker owns the COM connection. Each `run`
executes a Python step in the same namespace, so a user can watch the model grow in the window.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import queue
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import traceback
from multiprocessing import AuthenticationError
from multiprocessing.connection import Client, Listener
from pathlib import Path

INFO = "session.json"
LOG = "console.log"
EMPTY_LIBRARY = (
    "NewModel created an empty class library. Ask the user to open Manage Class Library in Plant "
    "Simulation, select the objects and choose Apply to New Models, or use --model with a saved blank .spp."
)


def guarded(source: str) -> str:
    """Put an unconditional return before the source. Plant Simulation parses it and runs none of it."""
    lines = source.removeprefix("\ufeff").replace("\r\n", "\n").split("\n")
    first = next((i for i, s in enumerate(lines) if s.strip() and not s.lstrip().startswith("--")), None)
    declared = []
    if first is not None and re.match(r"\s*(param\b|->)", lines[first], re.I):
        head, _, rest = lines[first].split("--", 1)[0].partition(";")
        names = re.sub(r"^\s*param\b", "", head.split("->", 1)[0], flags=re.I)
        for name, kind in re.findall(r"([^:]+):\s*([^,]+)(?:,|$)", names):
            declared.append("var " + re.sub(r"\bbyref\s+", "", name, flags=re.I).strip() + ": " + kind.strip())
        lines = [*declared, rest, *lines[first + 1:]]
    return "\n".join(["-> any", "return true", *lines])


def dialogs(pid: int, close: bool = False) -> list[str]:
    """Texts of the message boxes this process shows. Some errors appear only there and block the run."""
    try:
        import win32con
        import win32gui
        import win32process
    except ImportError:
        return []
    found = []

    def visit(window, _):
        if win32gui.IsWindowVisible(window) and win32gui.GetClassName(window) == "#32770" and \
                win32process.GetWindowThreadProcessId(window)[1] == pid:
            texts = []
            win32gui.EnumChildWindows(window, lambda w, _: texts.append((win32gui.GetClassName(w), win32gui.GetWindowText(w))) or True, None)
            message = " ".join(text for kind, text in texts if kind == "Static" and text)
            # An object dialog the user opened also has edit fields or tabs. Leave it alone.
            if message and {kind for kind, _ in texts} <= {"Static", "Button"}:
                found.append(message)
                if close and sum(kind == "Button" for kind, _ in texts) == 1:
                    win32gui.PostMessage(window, win32con.WM_CLOSE, 0, 0)
        return True

    win32gui.EnumWindows(visit, None)
    return found


class Tools:
    """Helpers available to every step. Each one covers a failure that raw COM calls hide."""

    def __init__(self, ps, folder: Path, pid: int = 0):
        self.ps, self.folder, self.pid, self.seen = ps, folder, pid, 0

    def e(self, script: str, *args):
        """Run SimTalk with up to two arguments. Statements before an error stay applied."""
        if len(args) > 2:  # Documented as three, but 2404 drops the third one.
            raise ValueError("Pass at most two arguments")
        return self.ps.ExecuteSimTalk(script, *args)

    def children(self, path: str = "basis") -> list[str]:
        text = self.e(
            "param p: string -> string\nvar o: object := basis\nif p /= \"basis\"\n\to := str_to_obj(p)\nend\n"
            "var s: string\nfor var i := 1 to o.NumNodes\n\ts += o.node(i).Name + strChr(10)\nnext\nreturn s", path)
        return text.split("\n")[:-1]

    def add(self, cls: str, parent: str, name: str, x: int | None = None, y: int | None = None) -> str:
        """Create a named object. A duplicate name raises, unlike createObject, which renames silently."""
        if not re.fullmatch(r"[^\W\d]\w*", name):
            raise ValueError(f"{name!r} is not a valid object name")
        # Use an object reference. A plain path to a Method or Variable would call or read it.
        place = "" if x is None or y is None else f"o.XPos := {int(x)}\no.YPos := {int(y)}\n"
        path = self.e(
            "param c, p: string -> string\nvar k: object := str_to_obj(c)\nvar f: object := str_to_obj(p)\n"
            f'if k = void or f = void\n\treturn ""\nend\nvar o: object := k.derive(f, "{name}")\n{place}return to_str(o)',
            cls, parent)
        if path.lower() != f"{parent}.{name}".lower():
            raise RuntimeError(f"Cannot create {name} from {cls} in {parent}. Got {path!r}")
        return path

    def connect(self, start: str, end: str) -> str:
        path = self.e(
            "param a, b: string -> string\nvar c: object := .MaterialFlow.Connector.connect(str_to_obj(a), str_to_obj(b))\n"
            "if c = void\n\treturn \"\"\nend\nreturn to_str(c)", start, end)
        if not path:
            raise RuntimeError(f"Cannot connect {start} to {end}")
        return path

    def check(self, source: str) -> None:
        """Raise on a syntax error without running the source. Object names are not checked."""
        self.e(guarded(source))

    def put_method(self, path: str, source: str) -> None:
        """Check, write and read back a Method. Assigning Program directly accepts broken source."""
        source = source.replace("\r\n", "\n")
        try:
            self.check(source)
        except Exception as exc:
            raise ValueError(f"{path}: {explain(exc)}") from exc
        stored = self.e(
            "param p, s: string -> string\nvar m: object := str_to_obj(p)\nm.Program := s\nreturn m.Program", path, source)
        if stored.replace("\r\n", "\n").strip() != source.strip():
            raise RuntimeError(f"Stored source differs in {path}")

    def errors(self) -> list[str]:
        """New console lines since the last call, including Method path and line of a failure."""
        log = self.folder / LOG
        text = log.read_text(encoding="utf-8-sig", errors="replace") if log.is_file() else ""
        new, self.seen = text[self.seen:], len(text)
        return [s for s in new.splitlines() if s.strip() and "Log file opened" not in s]

    def dialogs(self, close: bool = False) -> list[str]:
        """Message box texts. With close=True, dismiss boxes that offer a single button."""
        return dialogs(self.pid, close)

    def simulate(self, controller: str, end: float | None = None, *, reset=True, fast=True, timeout=45.0) -> dict:
        """Run to the end time or stop. `completed` is true only when the clock reached a given end."""
        ps = self.ps
        self.errors()
        if reset:
            ps.ResetSimulation(controller)
        if end is not None:
            ps.SetValue(controller + ".End", float(end))
        ps.StartSimulation(controller, fast)
        limit = time.monotonic() + timeout
        shown = []
        while ps.IsSimulationRunning() and time.monotonic() < limit and not shown:
            time.sleep(0.05)
            shown = self.dialogs()
        shown = shown or self.dialogs()
        timed_out = bool(ps.IsSimulationRunning()) and not shown
        if ps.IsSimulationRunning():
            ps.StopSimulation()
        clock, failed = float(ps.GetValue(controller + ".SimTime")), bool(ps.HasSimulationError())
        done = end is not None and abs(clock - end) < 1e-6 and not failed and not timed_out and not shown
        return {"completed": done, "time": clock, "failed": failed or bool(shown), "timed_out": timed_out,
                "errors": self.errors() + shown}

    def checkpoint(self, label: str) -> str:
        """Save a numbered copy. The window keeps its own working file."""
        n = len(list(self.folder.glob("checkpoint-*.spp"))) + 1
        name = re.sub(r"[^\w-]+", "-", label)
        path = self.folder / f"checkpoint-{n:03d}-{name}.spp"
        self.save(path)
        return str(path)

    def save(self, path: Path) -> None:
        path = Path(path).resolve()
        if path.exists():
            raise FileExistsError(path)
        self.ps.SaveModel(str(path))
        if not path.is_file() or not path.stat().st_size:
            raise RuntimeError(f"Model was not saved to {path}")


def explain(exc: BaseException) -> str:
    """Keep the step's own lines. COM hides the useful sentence in excepinfo."""
    info = exc.args[2] if len(exc.args) > 2 and isinstance(exc.args[2], tuple) else None
    where = [f"step line {f.lineno}" for f in traceback.extract_tb(exc.__traceback__) if f.filename.startswith("step-")]
    if isinstance(exc, SyntaxError) and str(exc.filename).startswith("step-"):
        where = [f"step line {exc.lineno}"]
    text = info[2] if info and len(info) > 2 and info[2] else str(exc)
    return f"{type(exc).__name__}: {text}" + (f" ({', '.join(where)})" if where else "")


class Worker:
    """One thread owns COM. A second thread answers status and kill while a step is running."""

    poll = 1.0  # Seconds between checks for a window the user closed.

    def __init__(self, ps, pid: int, folder: Path, alive, kill, details: dict):
        self.ps, self.pid, self.folder, self.alive, self.kill = ps, pid, folder, alive, kill
        self.details, self.jobs, self.busy, self.count = details, queue.Queue(), None, 0
        tools = Tools(ps, folder, pid)
        names = ("e", "children", "add", "connect", "check", "put_method", "errors", "dialogs", "simulate", "checkpoint")
        self.tools = tools
        self.space = {"ps": ps, "folder": folder, "time": time, **{n: getattr(tools, n) for n in names}}

    def serve(self) -> None:
        key = secrets.token_bytes(32)
        with Listener(None, authkey=key) as listener:
            info = self.folder / INFO
            data = {"address": listener.address, "key": key.hex(), "worker": os.getpid(), "pid": self.pid, **self.details}
            draft = info.with_suffix(".tmp")
            draft.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            draft.replace(info)
            threading.Thread(target=self.accept, args=(listener,), daemon=True).start()
            try:
                self.work()
            finally:
                info.unlink(missing_ok=True)

    def accept(self, listener) -> None:
        while True:
            try:
                conn = listener.accept()
                msg = json.loads(conn.recv_bytes())
            except (OSError, EOFError, ValueError, AuthenticationError):
                if not (self.folder / INFO).exists():
                    return
                continue
            if msg["op"] == "status":
                reply(conn, {"ok": True, "busy": self.busy, "steps": self.count, "open": self.alive(self.pid), "pid": self.pid,
                             "dialogs": dialogs(self.pid), **self.details})
            elif msg["op"] == "kill":
                self.kill(self.pid)
                (self.folder / INFO).unlink(missing_ok=True)
                reply(conn, {"ok": True, "killed": self.pid})
                os._exit(0)
            elif self.busy is not None:
                reply(conn, {"ok": False, "error": f"Busy with {self.busy}. Check status, or stop --kill."})
            else:
                self.busy = msg["op"]
                self.jobs.put((conn, msg))

    def work(self) -> None:
        while True:
            try:
                conn, msg = self.jobs.get(timeout=self.poll)
            except queue.Empty:
                if not self.alive(self.pid):
                    return
                continue
            if not self.alive(self.pid):
                reply(conn, {"ok": False, "error": "The window was closed. Start a new session."})
                return
            result = self.step(msg["code"]) if msg["op"] == "run" else self.stop(msg)
            if msg["op"] == "stop" and result["ok"]:
                (self.folder / INFO).unlink(missing_ok=True)
                reply(conn, result)
                return
            self.busy = None
            reply(conn, result)

    def step(self, code: str) -> dict:
        self.count += 1
        name = f"step-{self.count:04d}"
        self.busy = name
        (self.folder / f"{name}.py").write_text(code, encoding="utf-8")
        out, error = io.StringIO(), None
        with contextlib.redirect_stdout(out):
            try:
                exec(compile(code, name, "exec"), self.space)
            except (Exception, SystemExit) as exc:
                error = explain(exc)
        result = {"ok": error is None, "step": name, "output": out.getvalue()}
        if error:
            result["error"] = error if self.alive(self.pid) else "The window was closed during this step. " + error
        (self.folder / f"{name}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return result

    def stop(self, msg: dict) -> dict:
        result = {"ok": True, "pid": self.pid}
        try:
            if msg["save"]:
                self.tools.save(Path(msg["save"]))
                result["saved"] = msg["save"]
            if msg["leave_open"]:
                return {**result, "window": "left open, no longer connected"}
            # Quit discards unsaved changes without asking, so the caller must choose explicitly.
            self.ps.Quit()
        except Exception as exc:
            return {**result, "ok": False, "error": explain(exc)}
        limit = time.monotonic() + 15
        while self.alive(self.pid) and time.monotonic() < limit:
            time.sleep(0.1)
        return {**result, "window": "still closing" if self.alive(self.pid) else "closed"}


def reply(conn, data: dict) -> None:
    with contextlib.suppress(OSError), conn:
        conn.send_bytes(json.dumps(data, ensure_ascii=False).encode())


def launch(folder: Path, version: str, source: Path | None, hidden: bool) -> None:
    """Worker process. Open a private instance, never one that existed before."""
    import win32api
    import win32con
    from win32com.client import DispatchEx
    from win32process import EnumProcesses

    def alive(pid):
        return pid in EnumProcesses()

    def kill(pid):
        win32api.TerminateProcess(win32api.OpenProcess(win32con.PROCESS_TERMINATE, False, pid), 1)

    before = set(EnumProcesses())
    ps = DispatchEx("Tecnomatix.PlantSimulation.RemoteControl." + version)
    pid = int(ps.GetCurrentProcessId())
    if pid <= 0 or pid in before or not alive(pid):
        raise RuntimeError("Cannot verify process ownership. Nothing was loaded or closed.")
    try:
        tools = Tools(ps, folder, pid)
        build = int(tools.e("-> integer;return applicationVersion"))
        major, _, minor = version.partition(".")
        if build // 1000 != int(major) * 1000 + int(minor or 0):
            raise RuntimeError(f"Requested {version}, got build {build}")
        # With message boxes off, closing the window drops the user's unsaved work without a prompt.
        ps.SetNoMessageBox(hidden)
        # Otherwise HasSimulationError stays false after a Method fails during a run.
        ps.SetStopSimulationOnError(True)
        ps.OpenConsoleLogFile(str(folder / LOG))
        ps.SetVisible(not hidden)
        work = folder / (source.name if source else "model.spp")
        digest = None
        if source:
            shutil.copyfile(source, work)
            digest = hashlib.sha256(work.read_bytes()).hexdigest()
        else:
            ps.NewModel()
            if "MaterialFlow" not in tools.children():
                raise RuntimeError(EMPTY_LIBRARY)
            ps.SaveModel(str(work))
            ps.CloseModel()
        ps.LoadModel(str(work))
        opened = Path(tools.e("-> string;return modelFile"))
        if not opened.samefile(work):
            raise RuntimeError(f"Unexpected model {opened}")
        details = {"model": str(work), "source": str(source) if source else None, "source_sha256": digest,
                   "build": build, "visible": not hidden, "library": tools.children()}
        worker = Worker(ps, pid, folder, alive, kill, details)
    except BaseException:
        with contextlib.suppress(Exception):
            ps.Quit()
        raise
    try:
        worker.serve()
    except BaseException:
        if hidden:  # Nobody could see or close this window.
            ps.Quit()
        raise


def ask(folder: Path, msg: dict, timeout: float) -> dict:
    info = folder / INFO
    if not info.is_file():
        return {"ok": False, "error": "No open session in this folder. The window may have been closed."}
    data = json.loads(info.read_text(encoding="utf-8"))
    try:
        with Client(data["address"], authkey=bytes.fromhex(data["key"])) as conn:
            conn.send_bytes(json.dumps(msg).encode())
            if not conn.poll(timeout):
                return {"ok": False, "error": "Still running. Do not resend it. Check status, then read the step's .json file."}
            return json.loads(conn.recv_bytes())
    except (OSError, EOFError) as exc:
        return {"ok": False, "error": f"The session worker is not reachable: {exc}. A window may still be open for the user to save."}


def start(args) -> dict:
    folder, source = args.dir.resolve(), args.model
    if source is not None:
        source = source.resolve(strict=True)
        if source.suffix.lower() != ".spp":
            raise ValueError("Choose a saved .spp")
    if folder.exists() and any(folder.iterdir()):
        raise ValueError("Choose a new or empty session folder")
    folder.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "_worker", str(folder), args.version]
    command += (["--model", str(source)] if source else []) + (["--hidden"] if args.hidden else [])
    detach = 0x00000008 | 0x00000200 if os.name == "nt" else 0  # DETACHED_PROCESS | NEW_PROCESS_GROUP
    with (folder / "worker.log").open("wb") as log:
        options = {"stdin": subprocess.DEVNULL, "stdout": log, "stderr": log, "cwd": folder}
        try:  # Some agent shells end every process in their job when a command returns.
            worker = subprocess.Popen(command, creationflags=detach | (0x01000000 if detach else 0), **options)
        except OSError:
            worker = subprocess.Popen(command, creationflags=detach, **options)
    limit = time.monotonic() + args.wait
    while time.monotonic() < limit:
        if (folder / INFO).is_file():
            return ask(folder, {"op": "status"}, 10)
        if worker.poll() is not None:
            tail = (folder / "worker.log").read_text(encoding="utf-8", errors="replace").strip().splitlines()
            return {"ok": False, "error": tail[-1] if tail else "Worker ended without a message"}
        time.sleep(0.1)
    return {"ok": False, "error": "Still starting. Check status before starting another one."}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="op", required=True)
    for name, text in {"start": "open a private window on a copy or a new model", "run": "execute a Python step",
                       "status": "report the session without waiting for a step", "stop": "end the session"}.items():
        sub = commands.add_parser(name, help=text)
        sub.add_argument("dir", type=Path, help="session folder")
        if name == "start":
            sub.add_argument("--version", required=True, help="COM version such as 24.4 or 16.0")
            origin = sub.add_mutually_exclusive_group(required=True)
            origin.add_argument("--model", type=Path, help="saved .spp to copy into the session")
            origin.add_argument("--new", action="store_true", help="new model with the user's default class library")
            sub.add_argument("--hidden", action="store_true", help="background work without a window")
            sub.add_argument("--wait", type=float, default=60)
        elif name == "run":
            sub.add_argument("file", help="Python file, or - for stdin")
            sub.add_argument("--timeout", type=float, default=60)
        elif name == "stop":
            choice = sub.add_mutually_exclusive_group(required=True)
            choice.add_argument("--save", type=Path, help="save to a new .spp, then close")
            choice.add_argument("--leave-open", action="store_true", help="hand the window to the user")
            choice.add_argument("--discard", action="store_true", help="close and lose unsaved changes")
            choice.add_argument("--kill", action="store_true", help="terminate only this session's hung process")
    worker = commands.add_parser("_worker")
    worker.add_argument("dir", type=Path)
    worker.add_argument("version")
    worker.add_argument("--model", type=Path)
    worker.add_argument("--hidden", action="store_true")
    args = parser.parse_args()
    if args.op == "_worker":
        launch(args.dir, args.version, args.model, args.hidden)
        return 0
    try:
        if args.op == "start":
            result = start(args)
        elif args.op == "run":
            code = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8-sig")
            result = ask(args.dir.resolve(), {"op": "run", "code": code}, args.timeout)
        elif args.op == "stop" and not args.kill:
            save = str(args.save.resolve()) if args.save else None
            result = ask(args.dir.resolve(), {"op": "stop", "save": save, "leave_open": args.leave_open}, 60)
        else:
            result = ask(args.dir.resolve(), {"op": "kill" if args.op == "stop" else "status"}, 10)
    except (OSError, ValueError) as exc:
        result = {"ok": False, "error": str(exc)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())

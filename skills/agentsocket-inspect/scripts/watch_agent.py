"""Bounded, read-only AgentSocket checks. Never activate, dismiss or modify a window."""
from __future__ import annotations

import argparse
import ctypes as ct
from ctypes import wintypes as wt
from datetime import datetime
import json
from pathlib import Path
import re
import socket
import sys
import time

from agent_socket import AgentSocket, DEFAULT_KEY


def plant_pid(sock):
    """Match the reverse side of this exact local TCP connection, then verify its executable."""
    if sys.platform != "win32" or sock is None:
        return None
    local, port = sock.getsockname()
    remote, server_port = sock.getpeername()
    if local != "127.0.0.1" or remote != local:
        return None
    table = ct.windll.iphlpapi.GetExtendedTcpTable
    size = wt.DWORD()
    # IPv4 TCP_TABLE_OWNER_PID_CONNECTIONS. Entries contain six DWORDs.
    if table(None, ct.byref(size), False, socket.AF_INET, 4, 0) != 122:
        return None
    buf = ct.create_string_buffer(size.value)
    if table(buf, ct.byref(size), False, socket.AF_INET, 4, 0):
        return None
    words = memoryview(buf).cast("B").cast("I")
    loopback = int.from_bytes(socket.inet_aton(local), "little")
    desired = (5, loopback, socket.htons(server_port), loopback, socket.htons(port))
    for i in range(1, 1 + words[0] * 6, 6):
        if tuple(words[i:i+5]) != desired:
            continue
        pid = words[i+5]
        kernel = ct.windll.kernel32
        kernel.OpenProcess.restype = wt.HANDLE
        handle = kernel.OpenProcess(0x1000, False, pid)
        if not handle:
            return None
        try:
            name = ct.create_unicode_buffer(1024)
            length = wt.DWORD(len(name))
            if kernel.QueryFullProcessImageNameW(wt.HANDLE(handle), 0, name, ct.byref(length)):
                if re.fullmatch(r"PlantSimulation\d*\.exe", Path(name.value).name, re.I):
                    return pid
        finally:
            kernel.CloseHandle(wt.HANDLE(handle))
    return None


def window_hints(pid):
    """Collect only counts. Window titles, control text and button contents are not exported."""
    if pid is None:
        return {"available": False}
    user = ct.windll.user32
    user.GetWindow.restype = wt.HWND
    result = dict(available=True, pid=pid, dialogs=0, disabledOwners=0, debugHints=0)

    def belongs(hwnd):
        process = wt.DWORD()
        user.GetWindowThreadProcessId(wt.HWND(hwnd), ct.byref(process))
        return process.value == pid

    @ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def inspect_window(hwnd, _):
        if belongs(hwnd) and user.IsWindowVisible(wt.HWND(hwnd)):
            hwnd = wt.HWND(hwnd)
            owner = user.GetWindow(hwnd, 4)  # GW_OWNER
            kind = ct.create_unicode_buffer(64)
            user.GetClassNameW(hwnd, kind, len(kind))
            if kind.value == "#32770":
                result["dialogs"] += 1
            if owner and belongs(owner) and not user.IsWindowEnabled(wt.HWND(owner)):
                result["disabledOwners"] += 1
            title = ct.create_unicode_buffer(256)
            user.GetWindowTextW(hwnd, title, len(title))
            if re.search(r"\b(debugger|error)\b|调试器|错误", title.value, re.I):
                result["debugHints"] += 1
        return True

    if not user.EnumWindows(inspect_window, 0):
        return {"available": False}
    return result


def console_evidence(path):
    """Read a bounded tail from an explicitly supplied local log, never a model-supplied path."""
    try:
        if str(path).startswith(("\\\\", "//")) or path.suffix.lower() not in (".log", ".txt"):
            return {"available": False}
        with path.open("rb") as stream:
            size = stream.seek(0, 2)
            stream.seek(max(0, size - 65536))
            text = stream.read(65536).decode("utf-8-sig", errors="replace")
    except OSError:
        return {"available": False}
    errors = re.findall(r"(?m)^([\d-]+ [\d:]+): Error in method '([^'\r\n]{1,512})' in line (\d+):", text)
    result = dict(available=True, tailOnly=size > 65536, matches=len(errors))
    if errors:
        at, source, line = errors[-1]
        result["lastMatch"] = dict(at=at, sourcePath=source, line=int(line))
    return result


IDENTITY = ("root", "rootUuid", "bridge", "bridgeUuid", "controllerUuid", "modelId")


def sample(client, status, cursor=None):
    """Use status alone for older components. Never infer global simulation success."""
    extensions = status.get("extensions", [])
    health = client.request("health") if "health" in extensions else status
    if not health["ok"]:
        return health
    if any(status.get(k) != health.get(k) for k in IDENTITY):
        return dict(ok=False, error="identity_changed")
    fields = (*IDENTITY, "mode", "canEdit", "canStop", "running", "simTime", "controllerState", "consoleLogActive",
              "changesAvailable", "noNextEvent", "nextEventTime",
              "latest", "retained", "historyAvailable", "lastError", "version")
    result = {k: health[k] for k in fields if k in health}
    result.update(ok=True, source="health" if "health" in extensions else "status", simulationError=None)
    if (cursor is not None and health.get("historyAvailable") and "errors" in extensions
            and cursor != health["latest"]):
        page = client.request("errors", after=cursor)
        if not page["ok"]:
            return page
        if any(health.get(k) != page.get(k) for k in IDENTITY):
            return dict(ok=False, error="identity_changed")
        result.update(latest=page["latest"], newErrors=page["items"],
                      truncated=page["truncated"], cursorAhead=page["cursorAhead"])
    return result


def watch(options):
    pid, cursor = None, None
    try:
        with AgentSocket(options.port, options.key_file, options.timeout) as client:
            pid = plant_pid(client.sock)
            status = client.request("status")
            if not status["ok"]:
                yield status
                return
            for index in range(options.samples):
                if index:
                    time.sleep(options.interval)
                    if "health" not in status.get("extensions", []):
                        current = client.request("status")
                        if not current["ok"]:
                            yield current
                            return
                        if any(current.get(k) != status.get(k) for k in IDENTITY):
                            yield dict(ok=False, error="identity_changed")
                            return
                        status = current
                result = sample(client, status, cursor)
                result["windows"] = window_hints(pid)
                yield result
                if not result["ok"]:
                    return
                cursor = result.get("latest")
    except (OSError, ValueError, KeyError) as exc:
        yield dict(ok=False, error="client_error", detail=type(exc).__name__, windows=window_hints(pid))


def main():
    parser = argparse.ArgumentParser(description="只读观察回包、控制器、错误摘要及窗口线索。每次采样输出一行 JSON。")
    parser.add_argument("--port", type=int, default=30012)
    parser.add_argument("--key-file", type=Path, default=DEFAULT_KEY)
    parser.add_argument("--timeout", type=float, default=5)
    parser.add_argument("--samples", type=int, default=1)
    parser.add_argument("--interval", type=float, default=1)
    parser.add_argument("--console-log", type=Path, help="可选的本机 2404 英文控制台 .log 或 .txt")
    args = parser.parse_args()
    if (not 1 <= args.port <= 65535 or not 1 <= args.samples <= 3600
            or not 0.2 <= args.interval <= 3600 or not 0 < args.timeout <= 300):
        parser.error("请检查端口、采样次数 1..3600、间隔 0.2..3600 秒、超时 0..300 秒")
    for row in watch(args):
        row["observedAt"] = datetime.now().astimezone().isoformat(timespec="seconds")
        if args.console_log:
            row["console"] = console_evidence(args.console_log)
        print(json.dumps(row, ensure_ascii=False), flush=True)
        if not row["ok"]:
            return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())

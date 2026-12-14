"""Local client for the Plant Simulation AgentSocket frame. Python 3.10+, no packages."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import secrets
import socket
import sys
from typing import Any

DEFAULT_KEY = Path(__file__).resolve().with_name(".agentsocket.key")
MAX_FRAME = 16384
MAX_REPLY = 4 * 65536 + 1
CATALOG = {
    "members": "列出原生成员名、类型、参数和接口权限",
    "attributes": "列出可识别的属性、分布和控制引用",
    "methods": "查看内置和自定义方法的签名，不执行",
    "controls": "读取控制槽及绑定对象",
    "custom": "列出自定义成员，读取支持类型的值",
    "getmany": "按给定顺序读取 1 至 50 个字段",
    "getall": "读取所有已开放字段的值",
    "distribution": "读取分布类型和参数文本，不抽样",
    "inheritance": "追踪指定字段的继承链和生效来源",
}


def init_key(path: Path = DEFAULT_KEY) -> None:
    """Create only. Never overwrite the credential that a live model may be using."""
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="ascii", newline="") as f:
        f.write(secrets.token_hex(32))


def encode_request(request: dict[str, Any], key: bytes) -> bytes:
    if not re.fullmatch(b"[0-9a-f]{64}", key):
        raise ValueError("密钥格式错误，需要 64 位小写十六进制字符")
    data = json.dumps(request, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    # RS lets the receiver discard a partial frame left by a disconnected client.
    frame = b"\x1e" + data.encode("ascii") + b" " + key
    if len(frame) > MAX_FRAME:
        raise ValueError(f"单条请求超过 {MAX_FRAME} 字节")
    return frame + b"\n"


class AgentSocket:
    """One connection per context, one request at a time. No automatic write retries."""

    def __init__(self, port: int = 30012, key_path: Path = DEFAULT_KEY, timeout: float = 5.0):
        self.port = port
        self.key_path = Path(key_path)
        self.timeout = timeout
        self.sock = None
        self.reader = None

    def __enter__(self) -> AgentSocket:
        if self.sock is not None:
            raise RuntimeError("连接已打开")
        self.sock = socket.create_connection(("127.0.0.1", self.port), self.timeout)
        self.reader = self.sock.makefile("rb")
        return self

    def close(self) -> None:
        if self.reader is not None:
            self.reader.close()
            self.reader = None
        if self.sock is not None:
            self.sock.close()
            self.sock = None

    def __exit__(self, *args: Any) -> None:
        self.close()

    def request(self, op: str, **params: Any) -> dict[str, Any]:
        if self.sock is None or self.reader is None:
            raise RuntimeError("请在 with AgentSocket() as client 代码块内请求")
        request_id = secrets.token_hex(8)
        frame = encode_request(
            {**params, "op": op, "id": request_id}, self.key_path.read_bytes().strip()
        )
        try:
            self.sock.sendall(frame)
            line = self.reader.readline(MAX_REPLY + 1)
            if not line.endswith(b"\n") or len(line) > MAX_REPLY:
                raise ConnectionError("响应不完整或超长，请先查询模型确认上次操作的结果")
            result = json.loads(line.decode("utf-8"))
            if not isinstance(result, dict) or not isinstance(result.get("ok"), bool):
                raise ValueError("响应不是有效的 AgentSocket 消息")
            # Authentication and parsing errors can precede extraction of the request ID.
            if result.get("id") != request_id and ("id" in result or result["ok"]):
                raise ValueError("请求与响应编号不一致")
            return result
        except (OSError, ValueError):
            self.close()
            raise

    def query_all(self, op: str, **params: Any) -> dict[str, Any]:
        """Collect a paged catalog response, pinning object identity after the first page."""
        if op not in CATALOG or op == "inheritance" or "attr" in params:
            raise ValueError("该命令不支持自动翻页")
        if params.get("offset", 0) != 0:
            raise ValueError("自动翻页从 0 开始，不能指定其他偏移")
        params.setdefault("limit", 50)
        params["offset"] = 0
        merged = None
        while True:
            page = self.request(op, **params)
            if not page["ok"]:
                return page
            if merged is None:
                params["uuid"] = page["uuid"]
                merged = {k: page[k] for k in ("ok", "path", "uuid", "total")}
                merged.update(items=[], pages=0)
            if (page["uuid"], page["path"], page["total"]) != (merged["uuid"], merged["path"], merged["total"]):
                raise ValueError("翻页时对象身份或成员总数发生变化，已丢弃本次结果")
            nxt = page["next"]
            if (nxt != params["offset"] + len(page["items"]) or nxt > page["total"]
                    or (nxt < page["total"] and not page["items"])):
                raise ValueError("返回分页范围不一致")
            merged["items"].extend(page["items"])
            merged["pages"] += 1
            merged["next"] = nxt
            if nxt == page["total"]:
                return merged
            params["offset"] = nxt


def value_arg(value: str) -> Any:
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value


def arguments() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Plant Simulation AgentSocket 本机客户端")
    p.add_argument("--port", type=int, default=30012)
    p.add_argument("--key-file", type=Path, default=DEFAULT_KEY)
    p.add_argument("--timeout", type=float, default=5.0)
    cmds = p.add_subparsers(dest="op", required=True)
    cmds.add_parser("init-key", help="仅在密钥不存在时创建")
    cmds.add_parser("status", help="模型根、模式、仿真时钟及运行状态")
    cmds.add_parser("health", help="查看控制器状态和请求错误摘要，未知状态返回 null")
    errors = cmds.add_parser("errors", help="读取最近的请求失败记录，按序号升序返回")
    errors.add_argument("--after", type=int, default=0, help="仅返回序号大于该值的记录")
    ls = cmds.add_parser("list", help="列举子对象，每页最多 50 个")
    ls.add_argument("path", nargs="?", default=".")
    ls.add_argument("--offset", type=int, default=0)
    library = cmds.add_parser("liblist", help="查看类库文件夹，. 表示 Basis")
    library.add_argument("path", nargs="?", default=".")
    library.add_argument("--offset", type=int, default=0)
    new_class = cmds.add_parser("libcreate", help="在类库中新建文件夹或派生类")
    new_class.add_argument("path", help="父文件夹绝对路径，如 .AgentDemo")
    new_class.add_argument("kind", choices=("Folder", "Frame", "Method", "Variable", "DataTable",
                                           "Station", "ParallelStation", "Buffer", "Store", "Source", "Drain"))
    new_class.add_argument("name")
    new_class.add_argument("--uuid", required=True, help="由 liblist 读取的父文件夹 UUID")
    info = cmds.add_parser("inspect", help="对象信息、状态及可用字段")
    info.add_argument("path", nargs="?", default=".")
    info.add_argument("--uuid", default=argparse.SUPPRESS)
    for op, description in CATALOG.items():
        sub = cmds.add_parser(op, help=description, description=description)
        sub.add_argument("path", help="相对模型或指定 Frame 类的对象路径，. 表示根")
        sub.add_argument("--uuid", default=argparse.SUPPRESS)
        sub.add_argument("--frame", default=argparse.SUPPRESS, help="受管类路径，如 .AgentDemo.质检.质检单元")
        sub.add_argument("--frame-uuid", dest="frameUuid", default=argparse.SUPPRESS)
        if op == "getmany":
            sub.add_argument("attrs", nargs="+", help="多个字段名，用空格隔开")
        if op == "inheritance":
            sub.add_argument("attr")
        else:
            if op == "distribution":
                sub.add_argument("attr", nargs="?", default=argparse.SUPPRESS)
            sub.add_argument("--offset", type=int, default=argparse.SUPPRESS)
            sub.add_argument("--limit", type=int, default=argparse.SUPPRESS, help="每页 1 至 50 项")
            sub.add_argument("--all", action="store_true", help="从首页自动合并所有页")
    add = cmds.add_parser("addattr", help="在物料流实例新增一个标量属性")
    add.add_argument("path")
    add.add_argument("attr")
    add.add_argument("type", choices=("integer", "real", "string", "boolean", "time"))
    add.add_argument("value", help="初值，string 原样传递，其他类型使用 JSON 值")
    add.add_argument("--uuid", required=True)
    method = cmds.add_parser("addmethod", help="在 Station 上安装固定的剩余件数方法")
    method.add_argument("path")
    method.add_argument("attr", choices=("AS_Remaining",))
    method.add_argument("--uuid", required=True)
    for name in ("get", "set", "cell", "setcell"):
        sub = cmds.add_parser(name)
        sub.add_argument("path")
        if name in ("get", "set"):
            sub.add_argument("attr")
        else:
            sub.add_argument("col", type=int)
            sub.add_argument("row", type=int)
        if name.startswith("set"):
            sub.add_argument("value", type=value_arg, help="JSON 值或普通字符串")
        sub.add_argument("--uuid", default=argparse.SUPPRESS)
    create = cmds.add_parser("create", help="在指定 Frame 建立对象，坐标为三维米制坐标")
    create.add_argument("kind")
    create.add_argument("name")
    create.add_argument("xyz", type=float, nargs=3, metavar=("X", "Y", "Z"))
    create.add_argument("--parent", dest="path", default=".")
    link = cmds.add_parser("connect", help="连接同层物料流对象")
    link.add_argument("path")
    link.add_argument("to")
    link.add_argument("--uuid", default=argparse.SUPPRESS)
    link.add_argument("--to-uuid", dest="toUuid", default=argparse.SUPPRESS)
    delete = cmds.add_parser("delete", help="按当前对象路径和 UUID 删除")
    delete.add_argument("path")
    delete.add_argument("--uuid", required=True)
    # Explicit operations prevent a v1.2 server from accidentally applying frame edits to the model.
    descriptions = {
        "framelist": "列出受管 Frame 类的内部对象",
        "frameinspect": "查看类或类内对象的信息、状态和字段",
        "frameget": "读取类内对象属性",
        "frameset": "写入类内对象属性",
        "framecell": "读取类内表格单元格",
        "framesetcell": "写入类内表格单元格",
        "framecreate": "在 Frame 类内放置基础对象或 Interface",
        "frameconnect": "在 Frame 类内连接两个对象",
        "frameinstantiate": "在 Frame 类内放置受管非 Frame 类",
        "instantiate": "在模型内创建受管类的实例",
    }
    for name, description in descriptions.items():
        sub = cmds.add_parser(name, help=description, description=description)
        write = name not in ("framelist", "frameinspect", "frameget", "framecell")
        if name.startswith("frame"):
            sub.add_argument("frame", help="类的绝对路径，如 .AgentDemo.质检.质检单元")
            sub.add_argument("--frame-uuid", dest="frameUuid", required=write,
                             default=argparse.SUPPRESS, help="该 Frame 类的 UUID")
        sub.add_argument("--uuid", required=write, default=argparse.SUPPRESS,
                         help="操作对象的 UUID，创建时填目标父 Frame，连接时填起点")
        if name in ("framelist", "frameinspect"):
            sub.add_argument("path", nargs="?", default=".")
            if name == "framelist":
                sub.add_argument("--offset", type=int, default=0)
        elif name in ("framecreate", "frameinstantiate", "instantiate"):
            if name == "framecreate":
                sub.add_argument("kind")
                sub.add_argument("--side", choices=("Left", "Right", "Top", "Bottom"),
                                 default=argparse.SUPPRESS, help="Interface 位于图标的哪一侧")
                sub.add_argument("--position", type=int, default=argparse.SUPPRESS, help="接口位置百分比")
            else:
                sub.add_argument("classPath", help="来源类绝对路径")
                sub.add_argument("--class-uuid", dest="classUuid", required=True)
            sub.add_argument("name")
            sub.add_argument("xyz", type=float, nargs=3, metavar=("X", "Y", "Z"))
            sub.add_argument("--parent", dest="path", default=".")
        elif name == "frameconnect":
            sub.add_argument("path")
            sub.add_argument("to")
            sub.add_argument("--to-uuid", dest="toUuid", required=True)
        else:
            sub.add_argument("path")
            if name.endswith("cell"):
                sub.add_argument("col", type=int)
                sub.add_argument("row", type=int)
            else:
                sub.add_argument("attr")
            if write:
                sub.add_argument("value", type=value_arg)
    return p.parse_args()


def main() -> int:
    opts = vars(arguments())
    op, key_file = opts.pop("op"), opts.pop("key_file")
    port, timeout = opts.pop("port"), opts.pop("timeout")
    try:
        if op == "init-key":
            init_key(key_file)
            result = {"ok": True, "key_file": str(key_file)}
        else:
            if op == "addattr" and opts["type"] != "string":
                opts["value"] = value_arg(opts["value"])
            with AgentSocket(port, key_file, timeout) as client:
                fetch = client.query_all if opts.pop("all", False) else client.request
                result = fetch(op, **opts)
    except (OSError, ValueError) as exc:
        hint = "写入超时后先查询结果，避免重复操作。"
        if isinstance(exc, ConnectionRefusedError):
            hint = "请检查实例 Socket 的 On、端口和当前模型的计算机访问权限。"
        elif isinstance(exc, FileNotFoundError):
            hint = "请确认客户端和模型使用同一份 .agentsocket.key。"
        elif isinstance(exc, FileExistsError):
            hint = "已保留现有密钥。"
        print(json.dumps({"ok": False, "error": "client_error", "message": str(exc),
                          "hint": hint}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())

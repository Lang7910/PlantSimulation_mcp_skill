"""Local client for the Plant Simulation AgentSocket frame. Python 3.10+, no packages."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import sys
from typing import Any

DEFAULT_KEY = Path(__file__).resolve().with_name(".agentsocket.key")
COMPONENT_VERSION = "2.0"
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

    def request(self, op: str, *, request_id: str | None = None, **params: Any) -> dict[str, Any]:
        if self.sock is None or self.reader is None:
            raise RuntimeError("请在 with AgentSocket() as client 代码块内请求")
        if request_id is None:
            request_id = secrets.token_hex(8)
        if not isinstance(request_id, str) or not re.fullmatch(r"[0-9a-f]{16}", request_id):
            raise ValueError("请求编号需要 16 位小写十六进制字符")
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

    def method_source(self, op: str, source: str, **params: Any) -> dict[str, Any]:
        """Stage UTF-8 source beside the model key. No program text travels in the request."""
        if op not in ("methodcheck", "methodset") or "token" in params or "sha3" in params:
            raise ValueError("仅支持本机检查或更新 Method")
        text = source.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
        if "\x00" in text or len(text) > 48000:
            raise ValueError("源码不能包含 NUL，长度上限为 48000 字符")
        token = secrets.token_hex(16)
        digest = hashlib.sha3_256(text.encode("utf-8")).hexdigest()
        path = self.key_path.with_name(f".agentsocket-{token}.simtalk")
        fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(text.encode("utf-8-sig"))
            result = self.request(op, **params, token=token, sha3=digest)
            if result["ok"] and result.get("sha3") != digest:
                raise ValueError("方法摘要不一致，请回读确认")
            return result
        finally:
            path.unlink(missing_ok=True)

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


def target_options(parser: argparse.ArgumentParser, *, write: bool = False) -> None:
    """Shared model or managed Frame addressing. Validate the Frame UUID on the server."""
    parser.add_argument("--uuid", required=write, default=argparse.SUPPRESS)
    parser.add_argument("--frame", default=argparse.SUPPRESS, help="已登记的 Frame 类绝对路径")
    parser.add_argument("--frame-uuid", dest="frameUuid", default=argparse.SUPPRESS)


def axis_arg(value: str) -> str | int:
    try:
        return int(value)
    except ValueError:
        return value


def table_commands(cmds) -> None:
    actions = {
        "tableinfo": "表格维度、索引、列名和列类型",
        "tableread": "按起始列、行、宽度和高度读取矩形区域",
        "tableformat": "对无数据行的表设置列名和标量类型",
        "tablewrite": "从指定列、行开始写入二维数组",
        "tableappend": "在表末按整行追加二维数组",
        "tableclear": "清除指定矩形的内容，保留列定义",
        "tableinsert": "插入一行或一列",
        "tabledelete": "删除指定行或列",
    }
    for name, description in actions.items():
        sub = cmds.add_parser(name, help=description, description=description)
        sub.add_argument("path")
        target_options(sub, write=name not in ("tableinfo", "tableread"))
        sub.add_argument("--expected-height", dest="expectedHeight", type=int, default=argparse.SUPPRESS)
        sub.add_argument("--expected-width", dest="expectedWidth", type=int, default=argparse.SUPPRESS)
        if name == "tableinfo":
            sub.add_argument("--offset", type=int, default=0)
            sub.add_argument("--limit", type=int, default=50)
        if name in ("tableread", "tablewrite", "tableclear"):
            sub.add_argument("col", type=axis_arg, help="列号或已有的文字列索引")
            sub.add_argument("row", type=axis_arg, help="行号或已有的文字行索引")
        if name in ("tableread", "tableclear"):
            sub.add_argument("width", type=int)
            sub.add_argument("height", type=int)
        if name in ("tablewrite", "tableappend", "tableclear"):
            sub.add_argument("--match", default=argparse.SUPPRESS, help="原范围的 tableread.digest")
        if name in ("tableformat", "tablewrite", "tableappend"):
            key = "columns" if name == "tableformat" else "rows"
            data = sub.add_mutually_exclusive_group(required=True)
            data.add_argument("--" + key, type=json.loads)
            data.add_argument("--file", type=Path, help="UTF-8 JSON 数组文件")
        if name in ("tableinsert", "tabledelete"):
            sub.add_argument("axis", choices=("row", "column"))
            sub.add_argument("position", type=int)
            if name == "tableinsert":
                sub.add_argument("--column", type=json.loads, default=argparse.SUPPRESS,
                                 help="新增列的 name、type 定义对象")


def method_commands(cmds) -> None:
    actions = {
        "methodinfo": "读取未加密 Method 的源码、继承状态及版本摘要",
        "methodcheck": "检查当前正文或 --file 指定的候选代码，不执行业务语句",
        "methodset": "按旧版本摘要更新 Method 或恢复继承",
        "methodcreate": "在指定父级新建空白 Method",
        "controlinfo": "检查入口或出口控制的绑定和继承",
        "bind": "绑定同层无参 Method，需要核对现有绑定",
        "unbind": "解除已核实的控制绑定或恢复继承",
    }
    for name, description in actions.items():
        sub = cmds.add_parser(name, help=description)
        target_options(sub, write=name in ("methodset", "methodcreate", "bind", "unbind"))
        if name == "methodcreate":
            sub.add_argument("name")
            sub.add_argument("xyz", type=float, nargs=3, metavar=("X", "Y", "Z"))
            sub.add_argument("--parent", dest="path", default=".")
            continue
        sub.add_argument("path")
        if name == "methodinfo":
            sub.add_argument("--out", type=Path, help="另存 UTF-8 源码到新 .simtalk 文件")
        elif name == "methodset":
            sub.add_argument("--revision", required=True, help="methodinfo 返回的原版本")
            source = sub.add_mutually_exclusive_group(required=True)
            source.add_argument("--file", type=Path)
            source.add_argument("--inherit", action="store_true", default=argparse.SUPPRESS)
        elif name == "methodcheck":
            sub.add_argument("--file", type=Path)
        elif name in ("controlinfo", "bind", "unbind"):
            sub.add_argument("slot", choices=("EntranceCtrl", "ExitCtrl"))
            if name == "bind":
                sub.add_argument("method")
                sub.add_argument("--method-uuid", dest="methodUuid", required=True)
                sub.add_argument("--revision", default=argparse.SUPPRESS)
                sub.add_argument("--expected", default="none", help="原方法 UUID，空绑定为 none")
            if name == "unbind":
                sub.add_argument("--expected", required=True, help="现有方法 UUID，空绑定为 none")
                sub.add_argument("--inherit", action="store_true", default=argparse.SUPPRESS)


def batch_commands(cmds) -> None:
    history = cmds.add_parser("changes", help="查看本实例最近 50 次受理的写请求摘要")
    history.add_argument("--after", type=int, default=0)
    for op, help_text in (("batchcheck", "预检可逆属性及单元格修改，返回原值和摘要"),
                          ("batch", "依据预检摘要执行批次。建议用 agent_batch.py 持久记录前后值"),
                          ("rollback", "按逆向计划和摘要受控回退。建议用 agent_batch.py 生成逆向计划")):
        sub = cmds.add_parser(op, help=help_text, argument_default=argparse.SUPPRESS)
        sub.add_argument("--file", type=Path, required=True, help="包含 1 至 16 步的 JSON 数组")
        sub.add_argument("--match", required=op != "batchcheck", help="对应 batchcheck 返回的 digest")
        sub.add_argument("--root-uuid", dest="rootUuid", required=op != "batchcheck")
        sub.add_argument("--frame", help="受管 Frame 类路径")
        sub.add_argument("--frame-uuid", dest="frameUuid")


def simulation_commands(cmds) -> None:
    actions = {
        "simstate": "查询控制器、时钟、结束时间和配置",
        "results": "在同一回调内读取 1 至 32 个对象的实时状态和统计",
        "simconfig": "配置结束时间、变体或实时倍率，先查询 simstate",
        "simstart": "启动或继续到已设置的结束时间，不隐式重置",
        "simstop": "发出暂停请求，不运行结束控制",
        "simreset": "重置时钟和在制品，可能触发已有重置控制",
    }
    for op, desc in actions.items():
        sub = cmds.add_parser(op, help=desc, argument_default=argparse.SUPPRESS)
        write = op not in ("simstate", "results")
        sub.add_argument("--root-uuid", dest="rootUuid", required=write)
        sub.add_argument("--uuid", required=write, help="控制器的 controllerUuid")
        sub.add_argument("--if-state", dest="ifState", help="仅用于需核对原时钟和配置的请求")
        if op == "simconfig":
            sub.add_argument("--end", type=float, help="相对仿真零点的结束秒数")
            sub.add_argument("--variant", type=int)
            sub.add_argument("--realtime", choices=(True, False), type=value_arg, metavar="true|false")
            sub.add_argument("--scale", type=float)
        elif op == "simreset":
            sub.add_argument("--confirm-reset", dest="confirmReset", action="store_true", required=True)
        elif op == "results":
            sub.add_argument("paths", nargs="+")
            sub.add_argument("--target-uuids", dest="targetUuids", nargs="+")


def arguments() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Plant Simulation AgentSocket 本机客户端")
    p.add_argument("--port", type=int, default=30012)
    p.add_argument("--key-file", type=Path, default=DEFAULT_KEY)
    p.add_argument("--timeout", type=float, default=5.0)
    p.add_argument("--model-id", dest="modelId", default=argparse.SUPPRESS,
                   help="v2.0 可在子命令前指定 status 返回的 modelId")
    cmds = p.add_subparsers(dest="op", required=True)
    cmds.add_parser("init-key", help="仅在密钥不存在时创建")
    cmds.add_parser("status", help="模型根、模式、仿真时钟及运行状态")
    cmds.add_parser("health", help="查看控制器状态和请求错误摘要，未知状态返回 null")
    errors = cmds.add_parser("errors", help="读取最近的请求失败记录，按序号升序返回")
    errors.add_argument("--after", type=int, default=0, help="仅返回序号大于该值的记录")
    method_commands(cmds)
    table_commands(cmds)
    simulation_commands(cmds)
    batch_commands(cmds)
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
    port_link = cmds.add_parser("portconnect", help="在模型内连接同级对象和 Frame 的显式入口或出口")
    port_link.add_argument("path")
    port_link.add_argument("to")
    port_link.add_argument("--uuid", required=True, help="起点 UUID")
    port_link.add_argument("--to-uuid", dest="toUuid", required=True, help="终点 UUID")
    port_link.add_argument("--unit-uuid", dest="unitUuid", required=True, help="接口所属 Frame 实例 UUID")
    port_link.add_argument("--root-uuid", dest="rootUuid", required=True)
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
            source_file = opts.pop("file", None)
            output = opts.pop("out", None)
            if output is not None and (output.suffix.lower() != ".simtalk" or output.exists()):
                raise ValueError("请指定尚不存在的 .simtalk 文件")
            if source_file is not None and source_file.name.lower() == ".agentsocket.key":
                raise ValueError("不能把密钥文件当作方法源码")
            if source_file is not None and op in ("tableformat", "tablewrite", "tableappend", "batchcheck", "batch", "rollback"):
                key = {"tableformat": "columns", "tablewrite": "rows", "tableappend": "rows"}.get(op, "steps")
                opts[key] = json.loads(source_file.read_text(encoding="utf-8-sig"))
                if not isinstance(opts[key], list):
                    raise ValueError("文件内容须为 JSON 数组")
                source_file = None
            with AgentSocket(port, key_file, timeout) as client:
                fetch = client.query_all if opts.pop("all", False) else client.request
                if source_file is not None:
                    result = client.method_source(op, source_file.read_text(encoding="utf-8-sig"), **opts)
                else:
                    result = fetch(op, **opts)
            if op == "methodinfo" and output is not None and result["ok"]:
                with output.open("x", encoding="utf-8", newline="") as stream:
                    stream.write(result.pop("source"))
                result["savedTo"] = str(output)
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
    return 0 if result["ok"] and result.get("valid", True) else 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())

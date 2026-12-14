"""Portable AgentSocket DataTable JSON with typed rows, explicit nulls and bounded requests."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys

from agent_socket import AgentSocket, DEFAULT_KEY, encode_request

FORMAT = "AgentSocket.table/1"
SCALARS = {"string", "integer", "real", "time", "boolean"}


def checked(result):
    if not result["ok"]:
        raise ValueError(result.get("error", "table_request_failed"))
    return result


def metadata(client, target):
    """Pin both the managed class and the table before following paginated metadata."""
    target = dict(target)
    if "frame" in target and "frameUuid" not in target:
        frame = checked(client.request("frameinspect", frame=target["frame"], path="."))
        target["frameUuid"] = frame["object"]["uuid"]
    page = checked(client.request("tableinfo", **target))
    if page["truncated"] or page["rowIndex"]:
        raise ValueError("仅交换 256 列、10000 行内且未打开行索引的表，避免丢失索引或截断")
    target.update(uuid=page["uuid"], expectedWidth=page["width"], expectedHeight=page["height"])
    names = list(page["columns"])
    while len(names) < page["width"]:
        more = checked(client.request("tableinfo", offset=len(names), **target))
        if not more["columns"] or more["uuid"] != page["uuid"] or more["next"] <= len(names):
            raise ValueError("列信息已变化")
        names.extend(more["columns"])
    page["columns"] = [dict(name=c["name"], type=c["type"]) for c in names]
    return target, page


def read_rows(client, target, start, width, height):
    """Split oversized replies until they fit. Never replay a failed write."""
    if not width or not height:
        return []

    def block(col, row, w, h):
        reply = client.request("tableread", **target, col=col, row=row, width=w, height=h)
        if reply.get("error") == "reply_too_large":
            if h > 1:
                mid = h // 2
                return block(col, row, w, mid) + block(col, row+mid, w, h-mid)
            if w > 1:
                mid = w // 2
                return [block(col, row, mid, 1)[0] + block(col+mid, row, w-mid, 1)[0]]
        data = checked(reply)["rows"]
        if len(data) != h or any(len(line) != w for line in data):
            raise ValueError("回包与请求范围不一致")
        return data

    rows = []
    step = 512 // width
    for i in range(0, height, step):
        rows.extend(block(1, start+i, width, min(height-i, step)))
    return rows


def validate(doc):
    if not isinstance(doc, dict) or doc.get("format") != FORMAT or type(doc.get("columnIndex")) is not bool:
        raise ValueError("需要 AgentSocket.table/1 文件")
    columns, rows = doc.get("columns"), doc.get("rows")
    if not isinstance(columns, list) or not 1 <= len(columns) <= 256:
        raise ValueError("需要 1 到 256 列")
    if not isinstance(rows, list) or len(rows) > 10000:
        raise ValueError("行数超出限制")
    seen = set()
    for column in columns:
        if not isinstance(column, dict) or set(column) != {"name", "type"} or column["type"] not in SCALARS:
            raise ValueError("仅支持名称和标量类型组成的列定义")
        name = column["name"]
        if doc["columnIndex"]:
            if not isinstance(name, str) or not name.strip() or len(name) > 120 or name.casefold() in seen:
                raise ValueError("列名必须唯一、非空且不超过 120 字符")
            seen.add(name.casefold())
        elif name is not None:
            raise ValueError("无列索引的表不能携带列标题")
    for y, row in enumerate(rows, 1):
        if not isinstance(row, list) or len(row) != len(columns):
            raise ValueError(f"第 {y} 行宽度错误")
        for x, (cell, col) in enumerate(zip(row, columns), 1):
            if cell is None:
                continue
            kind = col["type"]
            valid = ((kind == "string" and isinstance(cell, str) and len(cell) <= 8192 and "\x00" not in cell)
                     or (kind == "boolean" and type(cell) is bool)
                     or (kind == "integer" and type(cell) is int and -(2**31) <= cell < 2**31)
                     or (kind in ("real", "time") and type(cell) in (float, int) and math.isfinite(cell)))
            if not valid:
                raise ValueError(f"第 {x} 列第 {y} 行不匹配 {kind}")
    if rows and all(v is None for v in rows[-1]):
        raise ValueError("末行全空，无法保留表格高度")


def export_table(client, target):
    key, meta = metadata(client, target)
    data = read_rows(client, key, 1, meta["width"], meta["height"])
    _, end = metadata(client, key)
    if meta["columns"] != end["columns"] or meta["columnIndex"] != end["columnIndex"]:
        raise ValueError("读取期间列定义发生变化")
    doc = dict(format=FORMAT, columnIndex=meta["columnIndex"], columns=meta["columns"], rows=data,
               origin=dict(path=meta["path"], uuid=meta["uuid"]))
    validate(doc)
    return doc


def fits(req):
    try:
        encode_request(dict(req, id="0"*16), b"0"*64)
        return True
    except ValueError:
        return False


def import_table(client, target, doc, *, apply=False, append=False):
    """Preflight the entire file. Only append or fill an empty compatible destination."""
    validate(doc)
    if not target.get("uuid") or ("frame" in target and not target.get("frameUuid")):
        raise ValueError("导入需明确表格 UUID 和适用的 Frame 类 UUID")
    key, meta = metadata(client, target)
    columns, rows = doc["columns"], doc["rows"]
    width, height = len(columns), meta["height"]
    if meta["readOnly"] or (height and not append):
        raise ValueError("目标只读或已有数据，追加需显式指定 --append")
    if height + len(rows) > 10000 or (meta["maxHeight"] >= 0 and height + len(rows) > meta["maxHeight"]):
        raise ValueError("目标表行数不足")
    if meta["maxWidth"] >= 0 and width > meta["maxWidth"]:
        raise ValueError("目标表列数不足")
    plan = []
    if not meta["width"] and doc["columnIndex"]:
        plan.append(dict(op="tableformat", **key, columns=columns))
        key["expectedWidth"] = width
    elif not meta["width"] and not doc["columnIndex"]:
        if not rows or any(c["type"] != "string" for c in columns):
            raise ValueError("无标题空表只支持原生字符串列，其他类型请先匹配目标结构")
    elif meta["columns"] != columns or meta["columnIndex"] != doc["columnIndex"]:
        raise ValueError("目标列名、顺序、类型或索引与输入不一致")
    pos = 0
    while pos < len(rows):
        count = min(512 // width, len(rows)-pos)
        while count:
            block = rows[pos:pos+count]
            req = dict(op="tablewrite", **key, col=1, row=height+pos+1, rows=block)
            if fits(req):
                break
            count //= 2
        if not count:
            raise ValueError(f"第 {pos+1} 行超过单帧上限，请按列拆分后使用 tablewrite")
        plan.append(req)
        for dy, line in enumerate(block, pos+1):
            active = [i for i, v in enumerate(line, 1) if v is not None]
            if active:
                key.update(expectedHeight=height+dy, expectedWidth=max(key["expectedWidth"], max(active)))
        pos += count
    if not all(fits(req) for req in plan):
        raise ValueError("列定义超过单帧上限")
    result = dict(ok=True, preview=not apply, requests=len(plan), rows=len(rows), start=height+1, verified=False)
    if not apply:
        return result
    completed = 0
    try:
        for req in plan:
            checked(client.request(**req))
            completed += 1
        _, after = metadata(client, key)
        values = read_rows(client, key, height+1, width, len(rows))
        if values != rows or after["columns"] != columns:
            raise ValueError("写后回读不一致")
    except (ValueError, OSError) as exc:
        raise ValueError(f"已确认 {completed} 个写请求，立即停写并核对目标表。{exc}") from exc
    result["verified"] = True
    return result


def main():
    p = argparse.ArgumentParser(description="AgentSocket 本机表格 JSON 交换，不覆盖现有文件或非空表")
    p.add_argument("--key-file", type=Path, default=DEFAULT_KEY)
    p.add_argument("--port", type=int, default=30012)
    actions = p.add_subparsers(dest="action", required=True)
    for name in ("export", "import"):
        cmd = actions.add_parser(name)
        cmd.add_argument("path")
        cmd.add_argument("--uuid", required=name == "import")
        cmd.add_argument("--frame")
        cmd.add_argument("--frame-uuid", dest="frameUuid")
        if name == "export":
            cmd.add_argument("--out", type=Path, required=True)
        else:
            cmd.add_argument("--file", type=Path, required=True)
            cmd.add_argument("--append", action="store_true")
            cmd.add_argument("--apply", action="store_true")
    args = p.parse_args()
    try:
        with AgentSocket(args.port, args.key_file) as client:
            status = checked(client.request("status"))
            target = {k: v for k, v in vars(args).items() if k in ("path", "uuid", "frame", "frameUuid") and v}
            target["rootUuid"] = status["rootUuid"]
            required = {"tableinfo", "tableread"}
            if args.action == "import":
                required.update(("tablewrite", "tableformat"))
            if not required <= set(status.get("extensions", [])):
                raise ValueError("当前实例没有所需表格命令")
            if args.action == "export":
                if args.out.suffix.lower() != ".json":
                    raise ValueError("请指定新 .json 文件")
                doc = export_table(client, target)
                with args.out.open("x", encoding="utf-8") as f:
                    json.dump(doc, f, ensure_ascii=False, allow_nan=False, indent=2)
                result = dict(ok=True, rows=len(doc["rows"]), out=str(args.out))
            else:
                if args.file.suffix.lower() != ".json":
                    raise ValueError("只接受 .json 文件")
                if args.apply and not status["canEdit"]:
                    raise ValueError("当前禁止修改")
                doc = json.loads(args.file.read_text(encoding="utf-8-sig"))
                result = import_table(client, target, doc, apply=args.apply, append=args.append)
    except (ValueError, OSError, OverflowError, TypeError) as exc:
        print(json.dumps(dict(ok=False, error=str(exc)), ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())

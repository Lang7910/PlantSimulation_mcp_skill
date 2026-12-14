"""Review, apply and undo guarded AgentSocket plans. Uses the Python standard library only."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sys

from agent_socket import AgentSocket, DEFAULT_KEY, MAX_FRAME

SCHEMA = "agentsocket-plan-v2"
CAPABILITIES = {"batchcheck", "batch", "changes", "rollback"}
IDENTITY = ("rootUuid", "bridgeUuid", "modelId")
FIELDS = ("op", "path", "uuid", "attr", "row", "col")
MAX_STEPS = 256
MAX_FILE_SIZE = 8 * 1024 * 1024


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def local_file(path, suffix):
    path = Path(path)
    if (str(path).startswith(("\\\\", "//")) or path.is_symlink() or ":" in path.name
            or path.suffix.lower() != suffix or str(path.resolve()).startswith(("\\\\", "//"))):
        raise ValueError(f"请选择本机 {suffix} 普通文件")
    return path


def unique_keys(pairs):
    item = {}
    for key, value in pairs:
        if key in item:
            raise ValueError("JSON 对象不允许重复键名")
        item[key] = value
    return item


def read_plan(path):
    path = local_file(path, ".json")
    if path.stat().st_size > MAX_FILE_SIZE:
        raise ValueError("计划文件过大")
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)


def checked(client, op, **kwargs):
    reply = client.request(op, **kwargs)
    if not reply["ok"]:
        raise ValueError(f"{op} {reply.get('error')} (id {reply.get('id', '?')}, step {reply.get('failedAt', '-')})")
    return reply


def identity(client, *, expected=None, write=False):
    state = checked(client, "status")
    if not CAPABILITIES <= set(state.get("extensions", ())) or not state.get("changesAvailable"):
        raise ValueError("需要同时启用批次和写入记录的 AgentSocket v2.0 组件")
    if not all(state.get(k) for k in IDENTITY):
        raise ValueError("组件未返回完整模型身份")
    who = {k: state[k] for k in IDENTITY}
    if expected is not None and who != expected:
        raise ValueError("工作模型、路径或桥接实例已变化")
    if write and (not state.get("canEdit") or state.get("running") is not False):
        raise ValueError("当前模型不可写，请核对菜单和仿真状态")
    return who


def step_for(item, *, reverse=False, guarded=True):
    step = {k: item[k] for k in FIELDS if k in item}
    step.update(value=item["before" if reverse else "value"],
                inherit=item["wasInherited" if reverse else "inherit"])
    if guarded:
        step.update(expect=item["value" if reverse else "before"],
                    expectInherited=item["inherit" if reverse else "wasInherited"],
                    expectType=item["type"])
        if "shape" in item:
            step["expectShape"] = item["shape"]
    return step


def _fits(op, scope, steps):
    # Reserve all protocol bytes including the request id, frame separators and authentication suffix.
    payload = dict(scope, op=op, id="0"*16, steps=steps)
    if op != "batchcheck":
        payload["match"] = "0"*64
    return len(canonical(payload)) + 66 <= MAX_FRAME


def _target(row):
    return row["uuid"], row.get("attr", "").casefold(), row.get("col"), row.get("row")


def prepare(client, steps, *, frame=None, frame_uuid=None, root_uuid=None, kind="batch", expected=None):
    """Plan all chunks against live state with no writes. Hash the exact preconditions and order."""
    if kind not in ("batch", "rollback"):
        raise ValueError("不支持的批次类型")
    if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_STEPS:
        raise ValueError("计划需为含 1 至 256 个操作的 JSON 数组")
    if not all(isinstance(step, dict) and step.get("op") in ("set", "setcell") for step in steps):
        raise ValueError("可逆批次只支持 set、setcell")
    who = identity(client, expected=expected)
    if root_uuid is not None and root_uuid != who["rootUuid"]:
        raise ValueError("模型根 UUID 不符")
    scope = {"rootUuid": who["rootUuid"], "modelId": who["modelId"]}
    if frame is not None:
        scope["frame"] = frame
    if frame_uuid is not None:
        if not frame:
            raise ValueError("缺少类作用域")
        scope["frameUuid"] = frame_uuid
    groups = []
    seen = set()
    cursor = 0
    while cursor < len(steps):
        size = min(16, len(steps) - cursor)
        while size:
            candidates = steps[cursor:cursor+size]
            if _fits("batchcheck", scope, candidates):
                preview = checked(client, "batchcheck", **scope, steps=candidates)
                if preview["modelId"] != who["modelId"] or preview["rootUuid"] != who["rootUuid"]:
                    raise ValueError("预检期间模型身份已变更")
                if frame is not None:
                    scope.setdefault("frameUuid", preview["uuid"])
                items = preview["items"]
                if len(items) != size or preview["uuid"] != scope.get("frameUuid", who["rootUuid"]):
                    raise ValueError("预检作用域或条数不一致")
                if all(_fits("rollback", scope, [step_for(r, reverse=rev) for r in items]) for rev in (False, True)):
                    break
            size //= 2
        if not size:
            raise ValueError(f"第 {cursor+1} 步或逆向计划超出单帧容量")
        for item in items:
            key = _target(item)
            if key in seen:
                raise ValueError("同一计划不能重复修改同一字段或单元格")
            seen.add(key)
        groups.append(dict(digest=preview["digest"], items=items))
        cursor += size
    plan = dict(schema=SCHEMA, kind=kind, model=who, scope=scope, groups=groups, count=len(steps))
    return dict(ok=True, preview=True, match=digest(plan), plan=plan)


def _log_key(client):
    raw = client.key_path.read_bytes().strip()
    if not re.fullmatch(rb"[0-9a-f]{64}", raw):
        raise ValueError("本机身份验证文件格式无效")
    return hmac.digest(raw, b"AgentSocket/v2.0/journal", "sha256")


class Journal:
    """Create only, with a chained MAC. Store data locally, never in the model."""
    def __init__(self, path, key):
        self.path = local_file(path, ".jsonl")
        self.key = key
        self.prev = ""

    def __enter__(self):
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
        self.file = os.fdopen(fd, "wb")
        return self

    def __exit__(self, *args):
        self.file.close()

    def add(self, event, **data):
        row = dict(event=event, at=datetime.now(timezone.utc).isoformat(), prev=self.prev, **data)
        row["mac"] = hmac.digest(self.key, canonical(row), "sha256").hex()
        self.file.write(canonical(row) + b"\n")
        self.file.flush()
        os.fsync(self.file.fileno())
        self.prev = row["mac"]


def records(client, journal):
    path = local_file(journal, ".jsonl")
    if path.stat().st_size > MAX_FILE_SIZE:
        raise ValueError("回退记录过大")
    key, prior, rows = _log_key(client), "", []
    with path.open("rb") as f:
        for line in f:
            row = json.loads(line, object_pairs_hook=unique_keys)
            if not isinstance(row, dict) or not line.endswith(b"\n"):
                raise ValueError("回退记录不完整")
            mac = row.pop("mac", None)
            if (not isinstance(mac, str) or row.get("prev") != prior
                    or not hmac.compare_digest(mac, hmac.digest(key, canonical(row), "sha256").hex())):
                raise ValueError("回退记录签名无效或本机密钥已变更")
            prior = mac
            rows.append(row)
    if (not rows or rows[0]["event"] != "prepared" or rows[0]["plan"]["schema"] != SCHEMA
            or rows[0]["match"] != digest(rows[0]["plan"])):
        raise ValueError("没有可核实的原始计划")
    return rows


def _verify_group(client, scope, items):
    # An inverse preview verifies the intended values, inheritance and object identities.
    inverse = [step_for(r, reverse=True) for r in reversed(items)]
    snapshot = checked(client, "batchcheck", **scope, steps=inverse)
    if len(snapshot["items"]) != len(items):
        raise ValueError("写后回读条数不符")
    for got, original in zip(snapshot["items"], reversed(items)):
        if (_target(got) != _target(original) or got["before"] != original["value"]
                or got["wasInherited"] != original["inherit"] or got["type"] != original["type"]
                or got.get("originUuid") != original.get("originUuid") or got.get("shape") != original.get("shape")):
            raise ValueError("写后回读不符")


def commit(client, preview, *, match, journal):
    """Write ahead of each request. Stop on ambiguity, never retry a write automatically."""
    plan = preview["plan"]
    if match != digest(plan) or match != preview["match"]:
        raise ValueError("预览摘要与当前计划不符，请核对未提交的变更")
    kind = plan["kind"]
    if plan["schema"] != SCHEMA or kind not in ("batch", "rollback"):
        raise ValueError("计划类型无效")
    identity(client, expected=plan["model"], write=True)
    scope = plan["scope"]
    # Validate all preconditions once more before any writes, including later groups.
    for group in plan["groups"]:
        checked(client, "batchcheck", **scope, match=group["digest"],
                steps=[step_for(r) for r in group["items"]])
    completed = 0
    with Journal(journal, _log_key(client)) as log:
        log.add("prepared", plan=plan, match=match)
        try:
            for index, group in enumerate(plan["groups"]):
                identity(client, expected=plan["model"], write=True)
                sent = secrets.token_hex(8)
                log.add("submitted", group=index, id=sent)
                reply = client.request(kind, request_id=sent, steps=[step_for(r) for r in group["items"]],
                                       match=group["digest"], **scope)
                if not reply["ok"]:
                    fields = {k: reply[k] for k in ("error", "errorSeq", "attempted", "completed", "failedAt") if k in reply}
                    log.add("rejected", group=index, id=sent, **fields)
                    raise ValueError(f"{kind} {reply.get('error')} (id {sent}, step {reply.get('failedAt', '-')})")
                if (reply.get("id") != sent or reply.get("digest") != group["digest"]
                        or reply.get("completed") != len(group["items"]) or not reply.get("changeSeq")
                        or reply.get("modelId") != plan["model"]["modelId"]):
                    raise ValueError("回执与原计划不一致")
                log.add("accepted", group=index, id=sent, changeSeq=reply["changeSeq"], completed=reply["completed"])
                _verify_group(client, scope, group["items"])
                completed += len(group["items"])
                log.add("verified", group=index, id=sent, completed=completed)
            if len(plan["groups"]) > 1:
                for group in plan["groups"]:
                    _verify_group(client, scope, group["items"])
        except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
            log.add("interrupted", verified=completed)
            raise ValueError(f"执行已停止，已回读 {completed} 步，请用 review 核实 {journal}。{exc}") from exc
        log.add("finished", completed=completed)
    return dict(ok=True, action=kind, completed=completed, verified=True, groups=len(plan["groups"]),
                journal=str(journal), match=match)


def _receipts(client, plan, events):
    """Cross-check a missing response against the finite model-side accepted-write history."""
    submitted = {e["group"]: e["id"] for e in events if e["event"] == "submitted"}
    answered = {e["group"]: e for e in events if e["event"] in ("accepted", "rejected")}
    evidence = {}
    unknown = set(submitted) - set(answered)
    recent = []
    if unknown:
        recent = checked(client, "changes", rootUuid=plan["model"]["rootUuid"])["items"]
    for i, req_id in submitted.items():
        group = plan["groups"][i]
        if i in answered:
            reply = answered[i]
            if reply["id"] != req_id:
                raise ValueError("记录与请求编号不一致")
            attempted = reply.get("attempted")
            if (reply["event"] == "rejected" and attempted is None
                    and reply.get("error") not in ("model_error", "reply_too_large")):
                attempted = 0
            evidence[i] = (reply.get("completed", 0), reply["event"], attempted)
        else:
            matches = [event for event in recent if event.get("id") == req_id and event["op"] == plan["kind"]
                       and event.get("uuid") == plan["scope"].get("frameUuid", plan["model"]["rootUuid"])
                       and event.get("count") == len(group["items"])]
            evidence[i] = (len(group["items"]), "changes", None) if len(matches) == 1 else (0, "unknown", None)
    return evidence


def review(client, journal, *, prepare_rollback=False):
    """Read a signed journal and live targets. Unknown or conflicting steps block automatic undo."""
    entries = records(client, journal)
    plan = entries[0]["plan"]
    identity(client, expected=plan["model"])
    scope = plan["scope"]
    evidence = _receipts(client, plan, entries)
    lines, inverse = [], []
    blocked = False
    for index, group in enumerate(plan["groups"]):
        count, source, attempted = evidence.get(index, (0, "not_submitted", 0))
        for k, item in enumerate(group["items"]):
            line = {key: item[key] for key in FIELDS if key in item}
            line.update(step=len(lines)+1, evidence=source)
            lines.append(line)
            if attempted is not None and k >= attempted:
                line["state"] = "not_submitted" if source == "not_submitted" else "not_attempted"
                continue
            try:
                probe = checked(client, "batchcheck", **scope, steps=[step_for(item, guarded=False)])
                live = probe["items"][0]
                if (probe["modelId"] != plan["model"]["modelId"] or live["type"] != item["type"]
                        or live.get("originUuid") != item.get("originUuid") or _target(live) != _target(item)
                        or live.get("shape") != item.get("shape")):
                    raise ValueError("目标、类型或来源发生变化")
                actual = (live["before"], live["wasInherited"])
                line.update(actual=actual[0], inherited=actual[1])
                if actual == (item["before"], item["wasInherited"]):
                    line["state"] = "before"
                elif actual != (item["value"], item["inherit"]):
                    line["state"] = "conflict"
                    blocked = True
                elif k < count:
                    line["state"] = "after"
                    inverse.append(step_for(item, reverse=True))
                else:
                    line["state"] = "unconfirmed"
                    blocked = True
            except ValueError as exc:
                line.update(state="unconfirmed", reason=str(exc))
                blocked = True
    result = dict(ok=not blocked, closed=entries[-1]["event"] == "finished", items=lines,
                  reversible=len(inverse), blocked=blocked)
    if prepare_rollback and not blocked and inverse:
        reverse = prepare(client, list(reversed(inverse)), frame=scope.get("frame"), frame_uuid=scope.get("frameUuid"),
                          root_uuid=scope["rootUuid"], expected=plan["model"], kind="rollback")
        result.update(reverse)
    return result


def main():
    p = argparse.ArgumentParser(description="批次预检、变更记录、核对与逆向回退")
    p.add_argument("--key-file", type=Path, default=DEFAULT_KEY)
    p.add_argument("--port", type=int, default=30012)
    p.add_argument("--timeout", type=float, default=5)
    actions = p.add_subparsers(dest="action", required=True)
    for name in ("preview", "apply", "review", "rollback"):
        cmd = actions.add_parser(name)
        if name in ("preview", "apply"):
            cmd.add_argument("--file", type=Path, required=True)
            cmd.add_argument("--frame")
            cmd.add_argument("--frame-uuid")
            cmd.add_argument("--root-uuid", required=name == "apply")
        if name != "preview":
            cmd.add_argument("--journal", type=Path, required=True)
        if name in ("apply", "rollback"):
            cmd.add_argument("--match", required=name == "apply")
        if name == "rollback":
            cmd.add_argument("--apply", action="store_true", help="实际回退，默认只预览")
            cmd.add_argument("--out", type=Path, help="新的回退记录 .jsonl，禁止覆盖原始记录")
    args = p.parse_args()
    try:
        with AgentSocket(args.port, args.key_file, args.timeout) as client:
            if args.action in ("preview", "apply"):
                result = prepare(client, read_plan(args.file), frame=args.frame, frame_uuid=args.frame_uuid,
                                 root_uuid=args.root_uuid)
                if args.action == "apply":
                    result = commit(client, result, match=args.match, journal=args.journal)
            else:
                undo = args.action == "rollback"
                result = review(client, args.journal, prepare_rollback=undo)
                if undo and args.apply:
                    if result["blocked"] or not result["reversible"]:
                        raise ValueError("存在未核实的操作、并发冲突，或所有项目已处于原值")
                    if not args.match or not args.out:
                        raise ValueError("请用回退预览的 --match 和新 --out 文件")
                    result = commit(client, result, match=args.match, journal=args.out)
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
        result = dict(ok=False, error=str(exc))
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())

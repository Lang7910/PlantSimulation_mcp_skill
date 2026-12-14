"""Bounded, opt-in experiments on a single local AgentSocket model. Never saves the model."""
from __future__ import annotations

import argparse
from contextlib import nullcontext
import json
import math
from pathlib import Path
import sys
import time

from agent_socket import AgentSocket, DEFAULT_KEY

RUN_OPS = {"simstate", "results", "simconfig", "simstart", "simstop", "simreset"}


def checked(client, op, **params):
    result = client.request(op, **params)
    if not result["ok"]:
        raise ValueError(f"{op} {result.get('error')} (id {result.get('id', '?')})")
    return result


def experiment(client, paths, *, end, variant=1, root_uuid=None, controller_uuid=None, model_id=None,
               apply=False, reset=False, fast=False, timeout=60, poll=.2,
               stop_on_timeout=False, report=None):
    """Preview by default. Explicit apply and both controller identifiers are required to run."""
    if report is None:
        report = {}
    report.update(ok=False, outcome="preflight", applied=False)
    if (not all(type(x) in (int, float) and math.isfinite(x) for x in (end, timeout, poll))
            or not .0001 <= end <= 10**9 or timeout <= 0 or poll < .02
            or type(variant) is not int or not 1 <= variant <= 2147483647):
        raise ValueError("结束时间、变体、观察时限或轮询间隔无效")
    if (not isinstance(paths, list) or not 1 <= len(paths) <= 32
            or not all(isinstance(p, str) and p for p in paths)):
        raise ValueError("请提供 1 至 32 个目标路径")
    status = checked(client, "status")
    if not RUN_OPS <= set(status.get("extensions", [])) or not status.get("controllerUuid"):
        raise ValueError("当前组件或控制器不支持仿真命令")
    refs = dict(rootUuid=status["rootUuid"], uuid=status["controllerUuid"])
    if model_id is not None and model_id != status.get("modelId"):
        raise ValueError("工作文件或桥接实例与预览不一致")
    if status.get("modelId"):
        refs["modelId"] = status["modelId"]
    if (root_uuid is not None and root_uuid != refs["rootUuid"]
            or controller_uuid is not None and controller_uuid != refs["uuid"]):
        raise ValueError("模型根或控制器 UUID 不符")
    if apply and (not root_uuid or not controller_uuid):
        raise ValueError("实际运行前请传入预览的 --root-uuid 和 --uuid")
    before = checked(client, "results", **refs, paths=paths)
    targets = [r["uuid"] for r in before["items"]]
    report.update(before=before, requested=dict(end=end, variant=variant, fast=fast, reset=reset,
                                               timeout=timeout, stopOnTimeout=stop_on_timeout))
    if before["running"] or before["resetting"]:
        raise ValueError("模型正在运行或重置")
    if (before["initialized"] or before["simTime"] > 0) and not reset:
        raise ValueError("当前模型有仿真状态，只有明确授权 --reset 才能开始新实验")
    if not apply:
        report.update(ok=True, outcome="preview")
        return report
    if not status["canEdit"] or not before["canControl"]:
        raise ValueError("当前模型不允许仿真控制")
    report["accepted"] = []

    def command(op, **options):
        report.update(outcome="command_unconfirmed", pending=op)
        ack = checked(client, op, **refs, **options)
        if ack.get("accepted") != op:
            raise ValueError("未取得匹配的控制器响应")
        report["accepted"].append({"op": op, "id": ack["id"]})
        report.pop("pending")
        report.update(applied=True, outcome="observing")

    def state():
        return checked(client, "simstate", **refs)

    if "health" in status["extensions"]:
        report["healthBefore"] = checked(client, "health", rootUuid=refs["rootUuid"])
    prior = before
    if reset:
        command("simreset", ifState=before["stateToken"], confirmReset=True)
        reset_limit = time.monotonic() + timeout
        while True:
            prior = state()
            if not (prior["resetting"] or prior["running"] or prior["initialized"] or prior["simTime"]):
                break
            if time.monotonic() >= reset_limit:
                report.update(outcome="reset_unconfirmed", lastState=prior)
                return report
            time.sleep(min(poll, max(0, reset_limit - time.monotonic())))
    command("simconfig", ifState=prior["stateToken"], end=end, variant=variant,
            **({"realtime": False} if fast else {}))
    config = state()
    report["configured"] = config
    if (abs(config["end"] - end) > .0001 or config["variant"] != variant
            or (fast and config["realtime"]) or config["initialized"] or config["running"]
            or config["resetting"] or not config["canControl"]):
        report["outcome"] = "config_conflict"
        return report
    # Pin the KPI subjects again after reset/configuration and before triggering model logic.
    query = dict(**refs, paths=paths, targetUuids=targets)
    checked(client, "results", **query, ifState=config["stateToken"])
    command("simstart", ifState=config["stateToken"])
    start = time.monotonic()
    deadline = start + timeout
    saw_active = False
    peak = 0
    while True:
        current = state()
        report.update(lastState=current, elapsed=round(time.monotonic() - start, 3))
        if (current["variant"] != variant or current["end"] != config["end"]
                or current["resetting"] or current["simTime"] < peak):
            report["outcome"] = "state_changed"
            return report
        peak = current["simTime"]
        saw_active |= current["running"] or current["initialized"] or peak > 0
        if not current["running"] and saw_active:
            outcome = "end_reached" if abs(peak - config["end"]) < .00005 else "stopped_early"
            if outcome == "stopped_early" and current.get("noNextEvent"):
                outcome = "events_exhausted"
            break
        if time.monotonic() >= deadline:
            outcome = "timeout"
            if current["running"] and stop_on_timeout and current["canControl"]:
                command("simstop")
                outcome = "timeout_stop_requested"
            break
        time.sleep(min(poll, max(0, deadline - time.monotonic())))
    report["outcome"] = outcome
    final = checked(client, "results", **query)
    report["result"] = final
    if outcome == "timeout_stop_requested" and not final["running"]:
        report["outcome"] = "timeout_stopped"
    if (final["end"] != config["end"] or final["variant"] != variant or final["resetting"]
            or final["simTime"] < peak or (outcome == "end_reached" and final["running"])):
        report["outcome"] = "state_changed"
    if "health" in status["extensions"]:
        report["healthAfter"] = checked(client, "health", rootUuid=refs["rootUuid"])
    # A completed clock is a timing observation. Independent simulation errors remain unknown.
    report["ok"] = report["outcome"] == "end_reached"
    return report


def main():
    p = argparse.ArgumentParser(description="有限时长的 AgentSocket 仿真实验，默认为预览")
    p.add_argument("--port", type=int, default=30012)
    p.add_argument("--key-file", type=Path, default=DEFAULT_KEY)
    p.add_argument("paths", nargs="+", help="同一时刻查询的对象路径")
    p.add_argument("--root-uuid", dest="root_uuid")
    p.add_argument("--model-id", help="v2.0 可指定预览返回的 modelId，防止另存副本混用")
    p.add_argument("--uuid", dest="controller_uuid", help="控制器 UUID")
    p.add_argument("--end", type=float, required=True)
    p.add_argument("--variant", type=int, default=1)
    p.add_argument("--reset", action="store_true", help="明确允许先重置仿真")
    p.add_argument("--fast", action="store_true", help="关闭实时模式并保留该设置")
    p.add_argument("--apply", action="store_true", help="实际配置并启动仿真")
    p.add_argument("--timeout", type=float, default=60, help="重置和运行各自的观察时限（秒）")
    p.add_argument("--poll", type=float, default=.2, help="轮询间隔（秒），最短 0.02")
    p.add_argument("--stop-on-timeout", action="store_true", help="超时后允许对仍在运行的控制器发一次暂停")
    p.add_argument("--out", type=Path, help="写入尚不存在的 .json 文件")
    opts = vars(p.parse_args())
    out, port, key = opts.pop("out"), opts.pop("port"), opts.pop("key_file")
    report = {}
    try:
        if out and out.suffix.lower() != ".json":
            raise ValueError("请选择新的 .json 文件")
        with out.open("x", encoding="utf-8") if out else nullcontext() as f:
            try:
                with AgentSocket(port, key) as client:
                    experiment(client, **opts, report=report)
            except (ValueError, OSError, OverflowError) as exc:
                report.update(ok=False, error=str(exc), hint="核对现有时钟、配置及请求记录。不要重放未确认的写入。")
            if f is not None:
                json.dump(report, f, ensure_ascii=False, allow_nan=False, indent=2)
    except (ValueError, OSError) as exc:
        report.update(ok=False, error=str(exc))
    print(json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())

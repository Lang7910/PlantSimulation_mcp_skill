"""Prepare a saved Plant Simulation model for AgentSocket, or check it without writing."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from ps_mcp.live import Target, client


def prepare(target: Target) -> dict:
    """Create the local key once. No writes to the .spp or global agent settings."""
    try:
        client.init_key(target.key)
        created = True
    except FileExistsError:
        created = False
    target.check_key()
    root = Path(__file__).resolve().parent
    return {
        "ok": True,
        "model": str(target.model),
        "key": "created" if created else "existing",
        "component": str(root / "components/AgentSocket.psobj"),
        "port": target.port,
        "next": "在目标 Frame 放置一个 AgentSocket 实例，保持只读，打开实例的 Socket，再加 --check 检查连接。",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="为已保存的 .spp 创建本地密钥，已有密钥保留。不会打开或修改模型。")
    parser.add_argument("model", type=Path, help="工作模型 .spp 的路径")
    parser.add_argument("--check", action="store_true", help="只查询在线状态并校验 v2 文件身份，不创建密钥")
    parser.add_argument("--port", type=int, default=30012, help="实例 Socket 的 TCP 端口")
    parser.add_argument("--timeout", type=float, default=5.0, help="连接和读取超时秒数")
    args = parser.parse_args(argv)
    try:
        target = Target.for_model(args.model, port=args.port, timeout=args.timeout)
        if args.check:
            with target.connect() as connection:
                result = target.status(connection)
        else:
            result = prepare(target)
    except (ValueError, OSError, OverflowError) as exc:
        result = dict(ok=False, error="project_error", message=str(exc))
        if isinstance(exc, (ConnectionError, TimeoutError)):
            result["hint"] = "请检查目标实例 Socket 的 On、端口、模型访问权限和弹窗。"
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())

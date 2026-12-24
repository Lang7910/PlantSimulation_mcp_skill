"""Plant Simulation MCP over stdio, connected to an open model through AgentSocket."""

from __future__ import annotations

import argparse
import json
import platform
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .live import Target, client
from .tools import agentsocket


def create_server(*, target: Target | None = None, read_only: bool = False) -> FastMCP:
    """Register the AgentSocket tools for one verified target."""
    mcp = FastMCP(
        "PlantSimulation",
        log_level="WARNING",
        instructions=(
            "Use ps_status first. Inspect live extensions and permissions. Use ps_help to "
            "choose ps_query or ps_edit. Never replay a write after an uncertain result."
        ),
    )
    agentsocket.register_tools(mcp, agentsocket.Bridge(target or Target(Path.cwd()), read_only))
    return mcp


def _log(message: str) -> None:
    print(message, file=sys.stderr)


def run_doctor(target: Target, read_only: bool, probe: bool) -> int:
    """Run local diagnostics. Only --probe sends the read-only status request."""
    print("Plant Simulation MCP Doctor")
    print(f"Python: {sys.version.split()[0]} ({sys.executable})")
    print(f"Platform: {platform.platform()}")
    print("AgentSocket client:", client.COMPONENT_VERSION)
    print("Target:", target.model or target.directory)
    print(f"Socket: 127.0.0.1:{target.port}")
    print("MCP read only:", read_only)
    try:
        target.check_key()
    except (ValueError, OSError) as exc:
        print("Key:", exc)
        return 1
    print("Key: ready")
    if probe:
        result = agentsocket.Bridge(target, read_only).call("status")
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result["ok"] else 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, prog="ps-mcp")
    parser.add_argument("command", nargs="?", choices=("serve", "doctor"), default="serve")
    location = parser.add_mutually_exclusive_group()
    location.add_argument(
        "--model", type=Path, help="saved .spp to verify against live v2 status (recommended)"
    )
    location.add_argument(
        "--model-dir", type=Path, help="key directory only, defaults to cwd (legacy compatible)"
    )
    parser.add_argument("--port", type=int, help="local AgentSocket port, default 30012")
    parser.add_argument("--timeout", type=float, help="socket timeout in seconds, default 5")
    parser.add_argument("--model-id", help="pin a previously verified v2 modelId")
    parser.add_argument(
        "--read-only", action="store_true", help="omit ps_edit even when the menu allows writes"
    )
    parser.add_argument("--probe", action="store_true", help="doctor only, query live status")
    args = parser.parse_args(argv)
    if args.probe and args.command != "doctor":
        parser.error("--probe requires doctor")
    options = {
        "port": 30012 if args.port is None else args.port,
        "timeout": 5.0 if args.timeout is None else args.timeout,
        "model_id": args.model_id,
    }
    try:
        if args.model:
            target = Target.for_model(args.model, **options)
        else:
            target = Target((args.model_dir or Path.cwd()).expanduser().resolve(), **options)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.command == "doctor":
        return run_doctor(target, args.read_only, args.probe)

    app = create_server(target=target, read_only=args.read_only)
    _log("Plant Simulation MCP Server")
    _log(f"Transport: stdio, AgentSocket 127.0.0.1:{target.port}")
    try:
        app.run(transport="stdio")
    except KeyboardInterrupt:
        _log("Interrupted; shutting down.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

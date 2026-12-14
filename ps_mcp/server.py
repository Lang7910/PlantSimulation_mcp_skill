"""Plant Simulation MCP over stdio. AgentSocket is the default live backend."""

from __future__ import annotations

import argparse
import json
import platform
import sys
from importlib import import_module, util
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .live import Target, client
from .tools import agentsocket

TOOL_MODULE_NAMES = ("agentsocket",)
COM_TOOL_MODULE_NAMES = (
    "connection",
    "explorer",
    "objects",
    "properties",
    "methods",
    "simulation",
    "tables",
    "visual",
)


def create_server(
    *, backend: str = "agentsocket", target: Target | None = None, read_only: bool = False
) -> FastMCP:
    """Create one backend only. Never attach COM tools on a live connection failure."""
    if backend == "agentsocket":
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
    if backend != "com" or target is not None or read_only:
        raise ValueError("COM cannot be combined with live model or read-only options")
    mcp = FastMCP(
        "PlantSimulationCOM",
        instructions=("Legacy COM tools for a separate, explicitly authorized automation session only."),
    )
    for name in COM_TOOL_MODULE_NAMES:
        import_module(f".tools.{name}", __package__).register_tools(mcp)
    return mcp


def _log(message: str) -> None:
    print(message, file=sys.stderr)


def run_doctor(backend: str, target: Target | None, read_only: bool, probe: bool) -> int:
    """Run local diagnostics. Only --probe sends the read-only status request."""
    print("Plant Simulation MCP Doctor")
    print(f"Python: {sys.version.split()[0]} ({sys.executable})")
    print(f"Platform: {platform.platform()}")
    print("Backend:", backend)
    if backend == "com":
        available = util.find_spec("win32com") is not None
        print("pywin32:", "available" if available else "missing, install .[com] on Windows")
        return 0 if available else 1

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
    parser.add_argument(
        "--backend",
        choices=("agentsocket", "com"),
        default="agentsocket",
        help="COM is an explicit legacy option for separate automation",
    )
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
    target = None
    if args.backend == "com":
        if (
            args.read_only
            or args.probe
            or any(
                value is not None
                for value in (args.port, args.timeout, args.model, args.model_dir, args.model_id)
            )
        ):
            parser.error("COM cannot be combined with AgentSocket options")
    else:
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
        return run_doctor(args.backend, target, args.read_only, args.probe)

    if args.backend == "com" and util.find_spec("win32com") is None:
        parser.error("Install .[com] on Windows for the legacy backend")
    app = create_server(backend=args.backend, target=target, read_only=args.read_only)
    _log("Plant Simulation MCP Server")
    _log(f"Transport: stdio, backend: {args.backend}")
    try:
        app.run(transport="stdio")
    except KeyboardInterrupt:
        _log("Interrupted; shutting down.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

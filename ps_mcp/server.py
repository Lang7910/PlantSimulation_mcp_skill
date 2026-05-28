"""
Plant Simulation MCP Server.
"""

import platform
import sys

from mcp.server.fastmcp import FastMCP

from .tools import connection, explorer, methods, objects, properties, simulation, tables, visual

TOOL_MODULE_NAMES = (
    "connection",
    "explorer",
    "objects",
    "properties",
    "methods",
    "simulation",
    "tables",
    "visual",
)


def create_server() -> FastMCP:
    """Create and configure the MCP server."""
    mcp = FastMCP("PlantSimulation")

    connection.register_tools(mcp)
    explorer.register_tools(mcp)
    objects.register_tools(mcp)
    properties.register_tools(mcp)
    methods.register_tools(mcp)
    simulation.register_tools(mcp)
    tables.register_tools(mcp)
    visual.register_tools(mcp)

    return mcp


def _log(message: str) -> None:
    print(message, file=sys.stderr)


def _doctor_lines() -> list[str]:
    try:
        import win32com.client  # noqa: F401

        pywin32_status = "available"
    except Exception as exc:
        pywin32_status = f"unavailable ({exc})"

    lines = [
        "Plant Simulation MCP Doctor",
        f"Python: {sys.version.split()[0]} ({sys.executable})",
        f"Platform: {platform.platform()}",
        f"pywin32: {pywin32_status}",
    ]
    lines.append("MCP command: ps-mcp")
    return lines


def run_doctor() -> None:
    """Print local environment diagnostics without starting stdio transport."""
    print("\n".join(_doctor_lines()))


def main() -> None:
    """Run the MCP server over stdio."""
    if len(sys.argv) > 1 and sys.argv[1] == "doctor":
        run_doctor()
        return

    _log("Plant Simulation MCP Server")
    _log("Transport: stdio")
    _log("Tool modules: " + ", ".join(TOOL_MODULE_NAMES))
    try:
        server.run(transport="stdio")
    except KeyboardInterrupt:
        _log("Interrupted; shutting down.")


server = create_server()


if __name__ == "__main__":
    main()

"""
Plant Simulation MCP Server.
"""

import sys

from mcp.server.fastmcp import FastMCP

from .tools import connection, docs, explorer, methods, objects, properties, simulation, tables, visual

TOOL_MODULE_NAMES = (
    "connection",
    "explorer",
    "objects",
    "properties",
    "methods",
    "simulation",
    "tables",
    "visual",
    "docs",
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
    docs.register_tools(mcp)

    return mcp


def _log(message: str) -> None:
    print(message, file=sys.stderr)


def main() -> None:
    """Run the MCP server over stdio."""
    _log("Plant Simulation MCP Server")
    _log("Transport: stdio")
    _log("Tool modules: " + ", ".join(TOOL_MODULE_NAMES))
    server.run(transport="stdio")


server = create_server()


if __name__ == "__main__":
    main()

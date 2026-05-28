"""
Plant Simulation MCP Server
统一注册所有工具模块
"""

from mcp.server.fastmcp import FastMCP
from .tools import connection, docs, explorer, methods, objects, properties, simulation, tables, visual


def create_server() -> FastMCP:
    """创建并配置 MCP 服务器"""
    mcp = FastMCP("PlantSimulation")
    
    # 注册所有工具模块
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


# 全局服务器实例
server = create_server()


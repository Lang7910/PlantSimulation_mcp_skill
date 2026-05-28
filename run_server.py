#!/usr/bin/env python
"""
Plant Simulation MCP 服务器启动脚本

使用方法:
    python run_server.py

配置 AI 编辑器 (如 Cline):
    在 mcp_config.json 中添加:
    {
        "mcpServers": {
            "plant-simulation": {
                "command": "python",
                "args": ["D:/path/to/run_server.py"]
            }
        }
    }
"""

import sys

# 输出到 stderr，因为 stdout 用于 MCP 通信
def log(msg: str):
    print(msg, file=sys.stderr)


if __name__ == "__main__":
    log("=" * 50)
    log("Plant Simulation MCP 服务器")
    log("=" * 50)
    log("")
    log("可用工具模块:")
    log("  - connection: 连接/模型管理")
    log("  - explorer:   项目树浏览")
    log("  - objects:    对象创建/删除/移动")
    log("  - properties: 属性读写")
    log("  - methods:    Method 代码管理")
    log("  - simulation: 仿真控制")
    log("  - tables:     DataTable/DataList 读写")
    log("  - docs:       本地帮助文档检索")
    log("")
    log("启动服务器 (stdio 模式)...")
    log("")
    
    from ps_mcp.server import server
    server.run(transport="stdio")

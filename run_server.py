#!/usr/bin/env python
"""Compatibility entry point for local MCP client configs."""

from ps_mcp.server import main


if __name__ == "__main__":
    raise SystemExit(main())

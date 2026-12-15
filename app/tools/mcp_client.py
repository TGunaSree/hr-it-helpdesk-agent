"""Async MCP client calling the standalone PostgreSQL MCP server over stdio."""

from __future__ import annotations

import json
import os
import sys
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.config import PROJECT_ROOT, get_settings


async def call_postgres_mcp_tool(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Invoke a tool on mcp_server.server via the Model Context Protocol (stdio)."""
    settings = get_settings()
    env = os.environ.copy()
    env["DATABASE_URL"] = settings.database_url
    env["PYTHONPATH"] = str(PROJECT_ROOT)

    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.server"],
        env=env,
        cwd=str(PROJECT_ROOT),
    )

    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, arguments)

    if getattr(result, "isError", False):
        error_text = "\n".join(
            getattr(block, "text", str(block)) for block in (result.content or [])
        )
        raise RuntimeError(f"MCP tool '{tool_name}' failed: {error_text}")

    # Parse structured or JSON text content returned by FastMCP
    if getattr(result, "structuredContent", None):
        return dict(result.structuredContent)

    texts = [
        getattr(block, "text", "")
        for block in (result.content or [])
        if getattr(block, "text", None)
    ]
    combined = "\n".join(texts).strip()
    if not combined:
        return {}
    try:
        parsed = json.loads(combined)
        return parsed if isinstance(parsed, dict) else {"result": parsed}
    except json.JSONDecodeError:
        return {"text": combined}

"""Integration test launching the real FastMCP stdio server over an MCP client."""

from __future__ import annotations

import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from pantrypilot.config import Settings


async def test_mcp_stdio_roundtrip(isolated_env: Settings) -> None:
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "pantrypilot.mcp_server.pantry_mcp"],
        env={**os.environ, "PANTRYPILOT_DB_PATH": str(isolated_env.db_path)},
    )
    async with (
        stdio_client(params) as (read_stream, write_stream),
        ClientSession(read_stream, write_stream) as session,
    ):
        await session.initialize()

        tools = await session.list_tools()
        tool_names = {t.name for t in tools.tools}
        assert {"mcp_list_pantry", "mcp_get_expiring", "mcp_upsert_pantry_item"} <= tool_names

        expiring_res = await session.call_tool("mcp_get_expiring", {"within_days": 3})
        payload = json.loads(expiring_res.content[0].text)  # type: ignore[union-attr]
        assert payload["status"] == "ok"
        assert payload["count"] >= 3

        upsert_res = await session.call_tool(
            "mcp_upsert_pantry_item",
            {
                "name": "kale",
                "quantity": 180,
                "unit": "g",
                "expires_on": "2027-01-10",
                "category": "produce",
            },
        )
        saved = json.loads(upsert_res.content[0].text)  # type: ignore[union-attr]
        assert saved["status"] == "ok"
        assert saved["item"]["name"] == "kale"

        summary = await session.read_resource("pantry://summary")  # type: ignore[arg-type]
        summary_data = json.loads(summary.contents[0].text)  # type: ignore[union-attr]
        assert summary_data["total_items"] > 0

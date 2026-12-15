"""Ticket creation via monday.com GraphQL API with Postgres MCP mock fallback."""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.config import get_settings
from app.tools.mcp_client import call_postgres_mcp_tool

logger = logging.getLogger(__name__)

MONDAY_API_URL = "https://api.monday.com/v2"


async def create_helpdesk_ticket(
    employee_id: str,
    category: str,
    priority: str,
    title: str,
    description: str,
) -> dict[str, Any]:
    """Create a support ticket in monday.com (if configured) or local Postgres mock store."""
    settings = get_settings()
    external_url: str | None = None
    monday_item_id: str | None = None

    if settings.has_monday_config:
        mutation = """
        mutation ($boardId: ID!, $itemName: String!, $columnValues: JSON!) {
            create_item (board_id: $boardId, item_name: $itemName, column_values: $columnValues) {
                id
                name
                url
            }
        }
        """
        variables = {
            "boardId": settings.monday_board_id,
            "itemName": f"[{category.upper()} | {priority.title()}] {title} ({employee_id.upper()})",
            "columnValues": json.dumps({}),
        }
        headers = {
            "Authorization": settings.monday_api_key,
            "Content-Type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    MONDAY_API_URL,
                    json={"query": mutation, "variables": variables},
                    headers=headers,
                )
                resp.raise_for_status()
                payload = resp.json()
            if "errors" in payload:
                logger.warning("monday.com API returned errors: %s", payload["errors"])
            else:
                item = (payload.get("data") or {}).get("create_item") or {}
                monday_item_id = item.get("id")
                external_url = item.get("url")
        except Exception as exc:
            logger.warning("monday.com ticket creation failed (%s); falling back to Postgres mock.", exc)

    db_result = await call_postgres_mcp_tool(
        "create_db_ticket",
        {
            "employee_id": employee_id,
            "category": category,
            "priority": priority,
            "title": title,
            "description": description,
            "external_url": external_url,
        },
    )

    if monday_item_id:
        db_result["mode"] = "monday.com + postgres"
        db_result["monday_item_id"] = monday_item_id
        db_result["external_url"] = external_url
    else:
        db_result["mode"] = "mock_postgres"
    return db_result

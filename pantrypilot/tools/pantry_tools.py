"""Pantry inventory FunctionTools and ADK MCP toolset builder."""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from typing import Any

from google.adk.tools import ToolContext
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters

from pantrypilot.config import Settings, get_settings
from pantrypilot.models import PantryItem
from pantrypilot.store import get_store


def build_pantry_mcp_toolset(settings: Settings | None = None) -> McpToolset:
    """Create an `McpToolset` wired to PantryPilot's local FastMCP stdio server.

    Only explicitly allow-listed tools are exposed to the agent (`tool_filter`).
    """
    cfg = settings or get_settings()
    env = {**os.environ, "PANTRYPILOT_DB_PATH": str(cfg.db_path)}
    return McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command=sys.executable,
                args=["-m", "pantrypilot.mcp_server.pantry_mcp"],
                env=env,
            ),
            timeout=cfg.mcp_timeout_seconds,
        ),
        tool_filter=["mcp_list_pantry", "mcp_get_expiring", "mcp_upsert_pantry_item"],
    )


def list_pantry_items(
    tool_context: ToolContext,
    category: str = "",
    include_empty: bool = False,
) -> dict[str, Any]:
    """List items currently in the household pantry ordered by nearest expiry.

    Args:
        category: Optional category filter (produce, dairy, protein, grains,
            canned, spices, bakery, frozen, other). Leave blank for all items.
        include_empty: When True, include items whose quantity has reached 0.

    Returns:
        Structured dictionary with `status`, `count`, and serialized `items`.
    """
    store = get_store()
    items = store.list_items(category=category or None, include_empty=include_empty)
    tool_context.state["temp:last_pantry_count"] = len(items)
    return {
        "status": "ok",
        "count": len(items),
        "items": [item.model_dump(mode="json") for item in items],
    }


def get_expiring_items(
    tool_context: ToolContext,
    within_days: int = 3,
) -> dict[str, Any]:
    """Find pantry ingredients expiring soon so meal planning rescues them first.

    Args:
        within_days: Number of days from today to look ahead (0 to 60).

    Returns:
        Structured dictionary listing expiring items and urgency notes.
    """
    if within_days < 0 or within_days > 60:
        return {
            "status": "error",
            "error": "within_days must be between 0 and 60.",
        }
    today = date.today()
    items = get_store().get_expiring_items(within_days=within_days, today=today)
    enriched = []
    for item in items:
        days_left = (item.expires_on - today).days
        payload = item.model_dump(mode="json")
        payload["days_until_expiry"] = days_left
        payload["urgency"] = (
            "expired" if days_left < 0 else ("critical" if days_left <= 1 else "soon")
        )
        enriched.append(payload)
    tool_context.state["expiring_ingredients"] = [item.name for item in items]
    return {
        "status": "ok",
        "within_days": within_days,
        "count": len(enriched),
        "items": enriched,
    }


def add_or_update_pantry_item(
    name: str,
    quantity: float,
    unit: str,
    expires_in_days: int | None = None,
    expires_on: str = "",
    category: str = "other",
    allergens: list[str] | None = None,
) -> dict[str, Any]:
    """Add a new ingredient to the pantry or update an existing item's stock.

    Provide either `expires_on` (YYYY-MM-DD) or `expires_in_days` (e.g. 7).

    Args:
        name: Ingredient name such as "baby spinach" or "rolled oats".
        quantity: Non-negative numeric amount.
        unit: Unit of measurement such as "g", "ml", "count", or "cloves".
        expires_in_days: Optional offset in days from today when `expires_on` is omitted.
        expires_on: Optional ISO-8601 expiry date (YYYY-MM-DD).
        category: One of produce, dairy, protein, grains, canned, spices, bakery, frozen, other.
        allergens: Optional list of allergen tags (e.g. ["dairy", "peanut"]).

    Returns:
        Structured dictionary with `status` and the saved `item`.
    """
    try:
        if expires_on:
            parsed_date = date.fromisoformat(expires_on)
        elif expires_in_days is not None:
            parsed_date = date.today() + timedelta(days=expires_in_days)
        else:
            parsed_date = date.today() + timedelta(days=7)

        item = PantryItem(
            name=name,
            quantity=quantity,
            unit=unit,
            expires_on=parsed_date,
            category=category,  # type: ignore[arg-type]
            allergens=allergens or [],
        )
    except Exception as exc:
        return {"status": "error", "error": f"Invalid pantry item: {exc}"}

    saved = get_store().upsert_item(item)
    return {"status": "ok", "item": saved.model_dump(mode="json")}


def consume_pantry_item(name: str, amount: float) -> dict[str, Any]:
    """Deduct a used amount from an existing pantry ingredient (floors at zero).

    Args:
        name: Ingredient name to deduct from.
        amount: Positive amount consumed in the item's stored unit.

    Returns:
        Structured dictionary with updated remaining quantity or error if missing.
    """
    if amount <= 0:
        return {"status": "error", "error": "amount must be greater than zero."}
    updated = get_store().consume_item(name=name, amount=amount)
    if updated is None:
        return {"status": "error", "error": f"Pantry item '{name}' was not found."}
    return {"status": "ok", "item": updated.model_dump(mode="json")}


def remove_pantry_item(name: str) -> dict[str, Any]:
    """Remove an ingredient completely from the pantry (e.g. discarded/expired).

    Args:
        name: Ingredient name to remove.

    Returns:
        Structured dictionary indicating whether the item was deleted.
    """
    deleted = get_store().delete_item(name)
    if not deleted:
        return {"status": "error", "error": f"Pantry item '{name}' was not found."}
    return {"status": "ok", "removed": name.strip().lower()}

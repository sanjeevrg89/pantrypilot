"""Standalone FastMCP stdio server exposing PantryPilot's synthetic pantry.

Run directly with:
    uv run python -m pantrypilot.mcp_server.pantry_mcp

Or attach from Google ADK via `McpToolset(connection_params=StdioConnectionParams(...))`.
"""

from __future__ import annotations

import json
from datetime import date

from mcp.server.fastmcp import FastMCP

from pantrypilot.models import PantryItem
from pantrypilot.store import get_store

mcp = FastMCP(
    name="pantrypilot-inventory",
    instructions=(
        "Read and inspect the synthetic household pantry inventory, expiring "
        "ingredients, and restock entries. All data is fictional."
    ),
)


@mcp.tool()
def mcp_list_pantry(category: str = "") -> dict[str, object]:
    """List non-empty synthetic pantry items ordered by nearest expiry date.

    Args:
        category: Optional category filter (produce, dairy, protein, grains, canned, other).
    """
    store = get_store()
    items = store.list_items(category=category or None)
    return {
        "status": "ok",
        "count": len(items),
        "items": [item.model_dump(mode="json") for item in items],
    }


@mcp.tool()
def mcp_get_expiring(within_days: int = 3) -> dict[str, object]:
    """Return pantry items expiring within the specified number of days.

    Args:
        within_days: Lookahead horizon in days (1 to 30).
    """
    if within_days < 0 or within_days > 90:
        return {"status": "error", "error": "within_days must be between 0 and 90"}
    store = get_store()
    items = store.get_expiring_items(within_days=within_days)
    return {
        "status": "ok",
        "within_days": within_days,
        "count": len(items),
        "items": [item.model_dump(mode="json") for item in items],
    }


@mcp.tool()
def mcp_upsert_pantry_item(
    name: str,
    quantity: float,
    unit: str,
    expires_on: str,
    category: str = "other",
) -> dict[str, object]:
    """Add or update a synthetic pantry item.

    Args:
        name: Ingredient name (e.g. "baby spinach").
        quantity: Non-negative numeric quantity.
        unit: Unit of measure (g, ml, count, cloves).
        expires_on: ISO-8601 expiry date (YYYY-MM-DD).
        category: Storage category (produce, dairy, protein, grains, canned, spices, bakery, frozen, other).
    """
    try:
        parsed_date = date.fromisoformat(expires_on)
        item = PantryItem(
            name=name,
            quantity=quantity,
            unit=unit,
            expires_on=parsed_date,
            category=category,  # type: ignore[arg-type]
        )
    except Exception as exc:
        return {"status": "error", "error": f"invalid pantry item: {exc}"}

    saved = get_store().upsert_item(item)
    return {"status": "ok", "item": saved.model_dump(mode="json")}


@mcp.resource("pantry://summary")
def pantry_summary_resource() -> str:
    """Return a JSON summary resource of current pantry counts and urgent expiries."""
    store = get_store()
    all_items = store.list_items()
    urgent = store.get_expiring_items(within_days=3)
    return json.dumps(
        {
            "total_items": len(all_items),
            "expiring_within_3_days": [i.name for i in urgent],
        },
        indent=2,
    )


def main() -> None:
    """Start the FastMCP server over stdio."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()

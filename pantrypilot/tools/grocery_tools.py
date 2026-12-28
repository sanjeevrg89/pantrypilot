"""Grocery diffing, pricing, budget validation, and HITL order confirmation."""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from google.adk.tools import ToolContext

from pantrypilot.config import get_settings
from pantrypilot.data.seed_data import RECIPES_BY_ID, SYNTHETIC_PRICE_CATALOG
from pantrypilot.models import GroceryLineItem
from pantrypilot.store import get_store

_FALLBACK_PACK_PRICE_USD = 3.50


def compute_grocery_diff(
    tool_context: ToolContext,
    recipe_ids: list[str],
    household_size: int | None = None,
) -> dict[str, Any]:
    """Compare required recipe ingredients against pantry stock and price missing packs.

    Args:
        recipe_ids: Ordered list of recipe IDs to cook.
        household_size: Servings needed per recipe (defaults to `user:household_size` or 2).

    Returns:
        Structured dictionary with `items` to buy, `estimated_total_usd`,
        `weekly_budget_usd`, and `within_budget` flag.
    """
    if not recipe_ids:
        return {"status": "error", "error": "recipe_ids cannot be empty."}

    servings_needed = household_size or int(tool_context.state.get("user:household_size", 2))
    if servings_needed < 1 or servings_needed > 20:
        return {"status": "error", "error": "household_size must be between 1 and 20."}

    required: dict[str, float] = defaultdict(float)
    units: dict[str, str] = {}
    unknown: list[str] = []

    for rid in recipe_ids:
        recipe = RECIPES_BY_ID.get(rid.strip())
        if recipe is None:
            unknown.append(rid)
            continue
        scale = servings_needed / recipe.servings
        for ing in recipe.ingredients:
            required[ing.name] += ing.quantity * scale
            units[ing.name] = ing.unit

    if unknown:
        return {"status": "error", "error": f"Unknown recipe IDs: {unknown}"}

    store = get_store()
    pantry_map = {item.name: item for item in store.list_items()}

    line_items: list[GroceryLineItem] = []
    already_in_pantry: list[str] = []

    for name in sorted(required):
        needed_qty = required[name]
        unit = units[name]
        existing = pantry_map.get(name)
        on_hand = existing.quantity if (existing is not None and existing.unit == unit) else 0.0
        missing = round(needed_qty - on_hand, 2)
        if missing <= 0:
            already_in_pantry.append(name)
            continue

        catalog = SYNTHETIC_PRICE_CATALOG.get(name)
        if catalog is not None and catalog.unit == unit:
            pack_size = catalog.pack_size
            pack_price = catalog.price_usd
            category = catalog.category
        else:
            pack_size = max(1.0, missing)
            pack_price = _FALLBACK_PACK_PRICE_USD
            category = "other"

        packs = max(1, math.ceil(missing / pack_size))
        line_cost = round(packs * pack_price, 2)
        line_items.append(
            GroceryLineItem(
                name=name,
                missing_quantity=missing,
                unit=unit,
                packs_to_buy=packs,
                pack_size=pack_size,
                unit_pack_price_usd=pack_price,
                estimated_cost_usd=line_cost,
                category=category,
            )
        )

    total_usd = round(sum(i.estimated_cost_usd for i in line_items), 2)
    settings = get_settings()
    budget_usd = float(
        tool_context.state.get("user:weekly_budget_usd", settings.default_weekly_budget_usd)
    )
    over_by = round(max(0.0, total_usd - budget_usd), 2)

    serialized = [item.model_dump(mode="json") for item in line_items]
    tool_context.state["latest_grocery_list"] = serialized
    tool_context.state["latest_grocery_total_usd"] = total_usd

    return {
        "status": "ok",
        "household_size": servings_needed,
        "item_count": len(serialized),
        "items": serialized,
        "covered_by_pantry": sorted(already_in_pantry),
        "estimated_total_usd": total_usd,
        "weekly_budget_usd": budget_usd,
        "within_budget": total_usd <= budget_usd,
        "over_budget_by_usd": over_by,
        "requires_human_confirmation": total_usd > settings.hitl_order_threshold_usd,
    }


def lookup_ingredient_prices(ingredient_names: list[str]) -> dict[str, Any]:
    """Look up synthetic reference pack prices for specific ingredients.

    Args:
        ingredient_names: List of ingredient names to price.

    Returns:
        Structured dictionary mapping each requested name to its reference price.
    """
    results: dict[str, Any] = {}
    for raw_name in ingredient_names:
        name = raw_name.strip().lower()
        catalog = SYNTHETIC_PRICE_CATALOG.get(name)
        if catalog is None:
            results[name] = {"found": False, "fallback_price_usd": _FALLBACK_PACK_PRICE_USD}
        else:
            results[name] = {"found": True, **catalog.model_dump(mode="json")}
    return {"status": "ok", "prices": results}


def submit_grocery_order(
    tool_context: ToolContext,
    items: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Place a synthetic grocery order with Human-in-the-Loop (HITL) approval.

    Orders exceeding `PANTRYPILOT_HITL_ORDER_THRESHOLD_USD` pause execution via
    ADK `tool_context.request_confirmation(...)` and resume only once a human
    explicitly approves or rejects the payload.

    Args:
        items: Optional list of grocery line-item dicts. Defaults to
            `state["latest_grocery_list"]` computed by `compute_grocery_diff`.

    Returns:
        Structured dictionary with `status` (`ok`, `pending_confirmation`, or `cancelled`)
        and synthetic order details.
    """
    raw_items = items if items is not None else tool_context.state.get("latest_grocery_list", [])
    if not raw_items:
        return {
            "status": "error",
            "error": "No grocery items to order. Call compute_grocery_diff first.",
        }

    try:
        parsed_items = [GroceryLineItem.model_validate(item) for item in raw_items]
    except Exception as exc:
        return {"status": "error", "error": f"Invalid grocery line item: {exc}"}

    total_usd = round(sum(i.estimated_cost_usd for i in parsed_items), 2)
    threshold = get_settings().hitl_order_threshold_usd
    user_id = str(
        getattr(getattr(tool_context, "_invocation_context", None), "user_id", None) or "demo-user"
    )

    if total_usd > threshold:
        confirmation = tool_context.tool_confirmation
        if confirmation is None:
            tool_context.request_confirmation(
                hint=(
                    f"Approve synthetic grocery order for ${total_usd:.2f} "
                    f"({len(parsed_items)} items, exceeds ${threshold:.2f} auto-approve limit)?"
                ),
                payload={
                    "total_usd": total_usd,
                    "item_count": len(parsed_items),
                    "threshold_usd": threshold,
                    "items": [i.model_dump(mode="json") for i in parsed_items],
                },
            )
            return {
                "status": "pending_confirmation",
                "total_usd": total_usd,
                "threshold_usd": threshold,
                "message": (
                    f"Order total ${total_usd:.2f} exceeds the ${threshold:.2f} confirmation "
                    "threshold. Waiting for user approval."
                ),
            }
        if not confirmation.confirmed:
            cancelled = get_store().create_order(
                user_id=user_id,
                items=parsed_items,
                total_usd=total_usd,
                status="cancelled",
                requires_confirmation=True,
            )
            return {
                "status": "cancelled",
                "order": cancelled.model_dump(mode="json"),
                "message": "Synthetic grocery order was declined by the user.",
            }

    order = get_store().create_order(
        user_id=user_id,
        items=parsed_items,
        total_usd=total_usd,
        status="confirmed",
        requires_confirmation=total_usd > threshold,
    )
    tool_context.state["last_order_id"] = order.order_id
    return {
        "status": "ok",
        "order": order.model_dump(mode="json"),
        "message": f"Synthetic grocery order {order.order_id} confirmed for ${total_usd:.2f}.",
    }

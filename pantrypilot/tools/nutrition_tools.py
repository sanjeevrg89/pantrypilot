"""Deterministic calorie, macronutrient, and expiry-rescue evaluation tools."""

from __future__ import annotations

from datetime import date
from typing import Any

from google.adk.tools import ToolContext

from pantrypilot.data.seed_data import RECIPES_BY_ID
from pantrypilot.store import get_store


def analyze_meal_plan_nutrition(
    tool_context: ToolContext,
    recipe_ids: list[str],
    days: int = 1,
) -> dict[str, Any]:
    """Compute per-person daily average calories and macros for a set of recipes.

    Assumes each planned recipe provides one serving per household member per
    occurrence in `recipe_ids`, divided evenly across `days`.

    Args:
        recipe_ids: List of recipe IDs in the candidate plan.
        days: Number of days covered by `recipe_ids` (1 to 14).

    Returns:
        Structured dictionary with totals, daily averages, and checks against
        the user's calorie and protein targets.
    """
    if days < 1 or days > 14:
        return {"status": "error", "error": "days must be between 1 and 14."}
    if not recipe_ids:
        return {"status": "error", "error": "recipe_ids must contain at least one recipe."}

    total_cal = 0
    total_protein = 0.0
    total_carbs = 0.0
    total_fat = 0.0
    total_fiber = 0.0
    unknown: list[str] = []

    for rid in recipe_ids:
        recipe = RECIPES_BY_ID.get(rid.strip())
        if recipe is None:
            unknown.append(rid)
            continue
        total_cal += recipe.nutrition.calories
        total_protein += recipe.nutrition.protein_g
        total_carbs += recipe.nutrition.carbs_g
        total_fat += recipe.nutrition.fat_g
        total_fiber += recipe.nutrition.fiber_g

    if unknown:
        return {"status": "error", "error": f"Unknown recipe IDs: {unknown}"}

    avg_cal = round(total_cal / days, 1)
    avg_protein = round(total_protein / days, 1)
    avg_carbs = round(total_carbs / days, 1)
    avg_fat = round(total_fat / days, 1)
    avg_fiber = round(total_fiber / days, 1)

    target_cal = int(tool_context.state.get("user:daily_calorie_target", 2000))
    target_protein = int(tool_context.state.get("user:daily_protein_min_g", 75))

    issues: list[str] = []
    if avg_cal < target_cal * 0.65:
        issues.append(
            f"Daily calories ({avg_cal} kcal) are well below target ({target_cal} kcal); add a snack or heartier meal."
        )
    elif avg_cal > target_cal * 1.25:
        issues.append(f"Daily calories ({avg_cal} kcal) exceed target ({target_cal} kcal) by >25%.")
    if avg_protein < target_protein * 0.75:
        issues.append(
            f"Daily protein ({avg_protein}g) is below minimum threshold ({round(target_protein * 0.75, 1)}g / target {target_protein}g)."
        )

    # Also compute expiry rescue coverage for zero-waste tracking.
    expiring = {i.name for i in get_store().get_expiring_items(within_days=3, today=date.today())}
    used_ingredients = {
        ing.name for rid in recipe_ids for ing in RECIPES_BY_ID[rid.strip()].ingredients
    }
    rescued = sorted(expiring & used_ingredients)
    rescue_score = round(len(rescued) / len(expiring), 3) if expiring else 1.0

    return {
        "status": "ok",
        "days": days,
        "recipe_count": len(recipe_ids),
        "daily_average": {
            "calories": avg_cal,
            "protein_g": avg_protein,
            "carbs_g": avg_carbs,
            "fat_g": avg_fat,
            "fiber_g": avg_fiber,
        },
        "targets": {
            "daily_calorie_target": target_cal,
            "daily_protein_min_g": target_protein,
        },
        "within_targets": len(issues) == 0,
        "issues": issues,
        "rescued_expiring_items": rescued,
        "expiry_rescue_score": rescue_score,
    }

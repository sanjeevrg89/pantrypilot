"""Recipe discovery, expiry-rescue scoring, and strict allergen validation tools."""

from __future__ import annotations

from datetime import date
from typing import Any

from google.adk.tools import ToolContext

from pantrypilot.data.seed_data import RECIPES_BY_ID, SYNTHETIC_RECIPES
from pantrypilot.store import get_store


def _user_allergies(tool_context: ToolContext | None, explicit: list[str] | None) -> set[str]:
    merged: set[str] = set()
    if tool_context is not None:
        stored = tool_context.state.get("user:allergies", [])
        if isinstance(stored, list):
            merged.update(str(a).strip().lower() for a in stored if str(a).strip())
    if explicit:
        merged.update(a.strip().lower() for a in explicit if a.strip())
    return merged


def search_recipes(
    tool_context: ToolContext,
    meal_type: str = "",
    diet_tags: list[str] | None = None,
    exclude_allergens: list[str] | None = None,
    max_prep_minutes: int | None = None,
    prioritize_expiring: bool = True,
) -> dict[str, Any]:
    """Search the synthetic recipe catalog and rank by expiry-rescue & pantry coverage.

    Household allergies stored in `user:allergies` are ALWAYS merged into the
    exclusion set so unsafe recipes cannot be returned accidentally.

    Args:
        meal_type: Optional filter: breakfast, lunch, dinner, or snack.
        diet_tags: Optional required tags (e.g. ["vegetarian", "gluten-free"]).
        exclude_allergens: Extra allergen tags to exclude beyond saved user profile.
        max_prep_minutes: Optional upper bound on preparation time in minutes.
        prioritize_expiring: Rank recipes using soon-to-expire items highest.

    Returns:
        Structured dictionary containing ranked recipe summaries and scores.
    """
    store = get_store()
    today = date.today()
    pantry_names = {item.name for item in store.list_items()}
    expiring_names = {item.name for item in store.get_expiring_items(within_days=3, today=today)}

    blocked_allergens = _user_allergies(tool_context, exclude_allergens)
    required_diets = {tag.strip().lower() for tag in (diet_tags or []) if tag.strip()}
    if not required_diets:
        saved_diets = tool_context.state.get("user:dietary_preferences", [])
        if isinstance(saved_diets, list):
            required_diets = {str(t).strip().lower() for t in saved_diets if str(t).strip()}

    disliked = {
        str(d).strip().lower()
        for d in tool_context.state.get("user:disliked_ingredients", [])
        if str(d).strip()
    }

    matches: list[dict[str, Any]] = []
    for recipe in SYNTHETIC_RECIPES:
        if meal_type and recipe.meal_type != meal_type.strip().lower():
            continue
        if max_prep_minutes is not None and recipe.prep_minutes > max_prep_minutes:
            continue
        recipe_allergens = set(recipe.allergens) | {
            a for ing in recipe.ingredients for a in ing.allergens
        }
        if blocked_allergens & recipe_allergens:
            continue
        if required_diets and not required_diets.issubset(set(recipe.diet_tags)):
            continue
        ing_names = {ing.name for ing in recipe.ingredients}
        if disliked & ing_names:
            continue

        covered = sorted(ing_names & pantry_names)
        rescued = sorted(ing_names & expiring_names)
        coverage_ratio = round(len(covered) / max(1, len(ing_names)), 3)
        rescue_ratio = (
            round(len(rescued) / max(1, len(expiring_names)), 3) if expiring_names else 0.0
        )
        score = round(
            (0.6 * rescue_ratio + 0.4 * coverage_ratio) if prioritize_expiring else coverage_ratio,
            3,
        )

        matches.append(
            {
                "id": recipe.id,
                "title": recipe.title,
                "meal_type": recipe.meal_type,
                "servings": recipe.servings,
                "prep_minutes": recipe.prep_minutes,
                "diet_tags": recipe.diet_tags,
                "allergens": sorted(recipe_allergens),
                "nutrition_per_serving": recipe.nutrition.model_dump(),
                "pantry_coverage_ratio": coverage_ratio,
                "rescued_expiring_items": rescued,
                "missing_ingredients": sorted(ing_names - pantry_names),
                "rank_score": score,
                "summary": recipe.summary,
            }
        )

    matches.sort(key=lambda r: (-float(r["rank_score"]), int(r["prep_minutes"]), str(r["id"])))
    tool_context.state["temp:candidate_recipe_ids"] = [m["id"] for m in matches]
    return {
        "status": "ok",
        "applied_allergen_exclusions": sorted(blocked_allergens),
        "applied_diet_filters": sorted(required_diets),
        "count": len(matches),
        "recipes": matches,
    }


def get_recipe_details(recipe_id: str) -> dict[str, Any]:
    """Retrieve the full ingredient list and cooking steps for a recipe ID.

    Args:
        recipe_id: Unique synthetic recipe identifier (e.g. "rec_red_lentil_spinach_curry").

    Returns:
        Structured dictionary containing the full serialized recipe or an error.
    """
    recipe = RECIPES_BY_ID.get(recipe_id.strip())
    if recipe is None:
        return {
            "status": "error",
            "error": f"Unknown recipe_id '{recipe_id}'. Call search_recipes first.",
        }
    return {"status": "ok", "recipe": recipe.model_dump(mode="json")}


def check_plan_allergens(
    tool_context: ToolContext,
    recipe_ids: list[str],
    allergies: list[str] | None = None,
) -> dict[str, Any]:
    """Deterministically verify that none of the planned recipes contain blocked allergens.

    Args:
        recipe_ids: List of recipe IDs included in a candidate meal plan.
        allergies: Optional explicit allergy list (merged with saved `user:allergies`).

    Returns:
        Structured dictionary with `safe` boolean, `violations`, and `unknown_recipe_ids`.
    """
    blocked = _user_allergies(tool_context, allergies)
    violations: list[dict[str, Any]] = []
    unknown: list[str] = []

    for rid in recipe_ids:
        recipe = RECIPES_BY_ID.get(rid.strip())
        if recipe is None:
            unknown.append(rid)
            continue
        recipe_allergens = set(recipe.allergens) | {
            a for ing in recipe.ingredients for a in ing.allergens
        }
        hits = sorted(blocked & recipe_allergens)
        if hits:
            violations.append(
                {
                    "recipe_id": recipe.id,
                    "recipe_title": recipe.title,
                    "matched_allergens": hits,
                }
            )

    return {
        "status": "ok",
        "safe": not violations and not unknown,
        "checked_allergens": sorted(blocked),
        "violations": violations,
        "unknown_recipe_ids": unknown,
    }

"""Session state (`user:` prefix), long-term memory, and artifact tools."""

from __future__ import annotations

from typing import Any

from google.adk.tools import ToolContext
from google.genai import types

from pantrypilot.models import UserPreferences


def _read_preferences_from_state(state: Any) -> UserPreferences:
    return UserPreferences(
        household_size=int(state.get("user:household_size", 2)),
        dietary_preferences=list(state.get("user:dietary_preferences", [])),
        allergies=list(state.get("user:allergies", [])),
        disliked_ingredients=list(state.get("user:disliked_ingredients", [])),
        weekly_budget_usd=float(state.get("user:weekly_budget_usd", 75.0)),
        daily_calorie_target=int(state.get("user:daily_calorie_target", 2000)),
        daily_protein_min_g=int(state.get("user:daily_protein_min_g", 75)),
        max_prep_minutes=int(state.get("user:max_prep_minutes", 45)),
    )


def get_user_preferences(tool_context: ToolContext) -> dict[str, Any]:
    """Read the household's persisted preferences from ADK `user:` session state.

    Returns:
        Structured dictionary with normalized `preferences`.
    """
    prefs = _read_preferences_from_state(tool_context.state)
    return {"status": "ok", "preferences": prefs.model_dump()}


def update_user_preferences(
    tool_context: ToolContext,
    household_size: int | None = None,
    dietary_preferences: list[str] | None = None,
    allergies: list[str] | None = None,
    disliked_ingredients: list[str] | None = None,
    weekly_budget_usd: float | None = None,
    daily_calorie_target: int | None = None,
    daily_protein_min_g: int | None = None,
    max_prep_minutes: int | None = None,
) -> dict[str, Any]:
    """Update one or more household preferences stored across sessions in `user:` state.

    Only non-None arguments are modified. Allergies and diet tags are normalized
    to lowercase and deduplicated.

    Args:
        household_size: Number of people eating each meal (1-12).
        dietary_preferences: Tags such as ["vegetarian", "gluten-free", "vegan"].
        allergies: Strict allergen exclusions (e.g. ["peanut", "dairy", "shellfish"]).
        disliked_ingredients: Ingredients to omit from suggestions.
        weekly_budget_usd: Target weekly grocery spend in USD.
        daily_calorie_target: Target daily calories per person.
        daily_protein_min_g: Minimum daily protein in grams per person.
        max_prep_minutes: Maximum preferred prep time per recipe.

    Returns:
        Structured dictionary with the validated updated `preferences`.
    """
    current = _read_preferences_from_state(tool_context.state).model_dump()
    updates = {
        "household_size": household_size,
        "dietary_preferences": dietary_preferences,
        "allergies": allergies,
        "disliked_ingredients": disliked_ingredients,
        "weekly_budget_usd": weekly_budget_usd,
        "daily_calorie_target": daily_calorie_target,
        "daily_protein_min_g": daily_protein_min_g,
        "max_prep_minutes": max_prep_minutes,
    }
    for key, value in updates.items():
        if value is not None:
            current[key] = value

    try:
        validated = UserPreferences.model_validate(current)
    except Exception as exc:
        return {"status": "error", "error": f"Invalid preferences: {exc}"}

    for key, value in validated.model_dump().items():
        tool_context.state[f"user:{key}"] = value

    return {"status": "ok", "preferences": validated.model_dump()}


async def save_meal_plan_artifact(
    tool_context: ToolContext,
    filename: str,
    content: str,
    mime_type: str = "text/markdown",
) -> dict[str, Any]:
    """Persist a generated meal plan or shopping list as a versioned ADK artifact.

    Args:
        filename: Artifact filename such as "meal_plan.md" or "shopping_list.json".
            Path separators are rejected for safety.
        content: UTF-8 text payload to save.
        mime_type: MIME type (e.g. "text/markdown" or "application/json").

    Returns:
        Structured dictionary containing `filename`, assigned `version`, and `bytes`.
    """
    clean_name = filename.strip()
    if not clean_name or "/" in clean_name or "\\" in clean_name or ".." in clean_name:
        return {
            "status": "error",
            "error": "filename must be a simple basename without path separators.",
        }
    if not content.strip():
        return {"status": "error", "error": "content must not be empty."}

    encoded = content.encode("utf-8")
    part = types.Part.from_bytes(data=encoded, mime_type=mime_type)
    version = await tool_context.save_artifact(filename=clean_name, artifact=part)
    tool_context.state["last_artifact_filename"] = clean_name
    tool_context.state["last_artifact_version"] = version
    return {
        "status": "ok",
        "filename": clean_name,
        "version": version,
        "mime_type": mime_type,
        "bytes": len(encoded),
    }


async def load_meal_plan_artifact(
    tool_context: ToolContext,
    filename: str,
    version: int | None = None,
) -> dict[str, Any]:
    """Load a previously saved meal plan artifact from the ADK ArtifactService.

    Args:
        filename: Artifact basename previously passed to `save_meal_plan_artifact`.
        version: Optional explicit integer version; omit for the latest version.

    Returns:
        Structured dictionary with decoded UTF-8 `content` or an error if not found.
    """
    part = await tool_context.load_artifact(filename=filename.strip(), version=version)
    if part is None:
        return {"status": "error", "error": f"Artifact '{filename}' was not found."}
    if part.inline_data is not None and part.inline_data.data is not None:
        text = part.inline_data.data.decode("utf-8", errors="replace")
        mime = part.inline_data.mime_type or "text/plain"
    else:
        text = part.text or ""
        mime = "text/plain"
    return {"status": "ok", "filename": filename, "mime_type": mime, "content": text}

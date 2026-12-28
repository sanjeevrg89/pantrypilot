"""Focused specialist sub-agents for pantry CRUD (with MCP) and preferences/memory."""

from __future__ import annotations

from typing import Any

from google.adk.agents import LlmAgent
from google.adk.models.base_llm import BaseLlm
from google.adk.tools import load_memory

from pantrypilot.callbacks.guardrails import input_safety_before_model
from pantrypilot.config import Settings
from pantrypilot.tools.memory_tools import (
    get_user_preferences,
    load_meal_plan_artifact,
    update_user_preferences,
)
from pantrypilot.tools.pantry_tools import (
    add_or_update_pantry_item,
    build_pantry_mcp_toolset,
    consume_pantry_item,
    get_expiring_items,
    list_pantry_items,
    remove_pantry_item,
)
from pantrypilot.tools.recipe_tools import get_recipe_details

ModelLike = str | BaseLlm


def build_pantry_manager(model: ModelLike, settings: Settings) -> LlmAgent:
    """Create the pantry inventory specialist, optionally backed by the local MCP server."""
    tools: list[Any] = [
        list_pantry_items,
        get_expiring_items,
        add_or_update_pantry_item,
        consume_pantry_item,
        remove_pantry_item,
        get_recipe_details,
    ]
    if settings.enable_mcp:
        tools.append(build_pantry_mcp_toolset(settings))

    return LlmAgent(
        name="pantry_manager",
        model=model,
        description=(
            "Inspects, adds, updates, consumes, or removes synthetic pantry items, "
            "checks expiring stock, and retrieves full recipe instructions."
        ),
        instruction=(
            "You manage the household's synthetic pantry inventory. Use the provided tools "
            "(including the allow-listed MCP pantry tools when available) to inspect items, "
            "highlight anything expiring within 3 days, record restocks, deduct used quantities, "
            "or remove discarded items. Always report exact quantities, units, and expiry dates."
        ),
        tools=tools,
        before_model_callback=input_safety_before_model,
    )


def build_preference_coach(model: ModelLike) -> LlmAgent:
    """Create the profile & long-term memory specialist (`user:` state + MemoryService)."""
    return LlmAgent(
        name="preference_coach",
        model=model,
        description=(
            "Reads or updates household dietary preferences, allergies, dislikes, household "
            "size, weekly budget, and nutrition targets, and recalls past sessions or saved artifacts."
        ),
        instruction=(
            "You manage the household's persistent profile and long-term memory. "
            "Use `get_user_preferences` and `update_user_preferences` to keep `user:` state "
            "accurate. When a user asks about something discussed in an earlier session, call "
            "`load_memory`. When asked for a previously saved meal plan, call "
            "`load_meal_plan_artifact`. Confirm every saved allergy or budget change clearly."
        ),
        tools=[
            get_user_preferences,
            update_user_preferences,
            load_meal_plan_artifact,
            load_memory,
        ],
        before_model_callback=input_safety_before_model,
    )

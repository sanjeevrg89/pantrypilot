"""Parallel research fan-out (`ParallelAgent`) for meal-planning context."""

from __future__ import annotations

from google.adk.agents import LlmAgent, ParallelAgent
from google.adk.models.base_llm import BaseLlm

from pantrypilot.callbacks.guardrails import input_safety_before_model
from pantrypilot.tools.grocery_tools import lookup_ingredient_prices
from pantrypilot.tools.pantry_tools import get_expiring_items
from pantrypilot.tools.recipe_tools import search_recipes

ModelLike = str | BaseLlm


def build_research_agent(model: ModelLike) -> ParallelAgent:
    """Fan out expiry audit, recipe search, and price lookup concurrently."""
    expiry_auditor = LlmAgent(
        name="expiry_auditor",
        model=model,
        description="Identifies pantry ingredients expiring within the next 3-5 days.",
        instruction=(
            "You audit the synthetic pantry for urgent expiries. Call `get_expiring_items` "
            "with `within_days=4` and summarize which ingredients should be rescued first, "
            "listing exact names, quantities, and days remaining."
        ),
        tools=[get_expiring_items],
        output_key="research_expiries",
        before_model_callback=input_safety_before_model,
    )

    recipe_scout = LlmAgent(
        name="recipe_scout",
        model=model,
        description="Finds allergy-safe synthetic recipes ranked by expiry rescue.",
        instruction=(
            "You discover candidate recipes for the household. Call `search_recipes` with "
            "`prioritize_expiring=True` (respecting any meal types, diet tags, or prep-time "
            "constraints mentioned by the user). Summarize the top 8 safe options with their "
            "exact `id`, `title`, `meal_type`, calories, protein, and `rescued_expiring_items`."
        ),
        tools=[search_recipes],
        output_key="research_recipes",
        before_model_callback=input_safety_before_model,
    )

    price_estimator = LlmAgent(
        name="price_estimator",
        model=model,
        description="Checks synthetic reference prices for common top-up ingredients.",
        instruction=(
            "You fetch current synthetic store prices for likely missing ingredients "
            "(such as blueberries, cucumber, broccoli, quinoa, red lentils, coconut milk, "
            "avocado, sweet potato, and apple) using `lookup_ingredient_prices`. "
            "Return a crisp price table noting budget-friendly vs premium items."
        ),
        tools=[lookup_ingredient_prices],
        output_key="research_prices",
        before_model_callback=input_safety_before_model,
    )

    return ParallelAgent(
        name="parallel_meal_research",
        description="Concurrently inspects expiring pantry items, safe recipes, and store prices.",
        sub_agents=[expiry_auditor, recipe_scout, price_estimator],
    )

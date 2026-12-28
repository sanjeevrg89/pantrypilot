"""Critic-refiner `LoopAgent` verifying allergen safety, budget, and macros."""

from __future__ import annotations

from google.adk.agents import LlmAgent, LoopAgent
from google.adk.models.base_llm import BaseLlm

from pantrypilot.callbacks.guardrails import (
    allergen_safety_before_tool,
    input_safety_before_model,
)
from pantrypilot.tools.grocery_tools import compute_grocery_diff
from pantrypilot.tools.nutrition_tools import analyze_meal_plan_nutrition
from pantrypilot.tools.recipe_tools import check_plan_allergens
from pantrypilot.tools.workflow_tools import exit_loop, record_plan_recipes

ModelLike = str | BaseLlm


def build_planning_loop(
    *,
    model: ModelLike,
    critic_model: ModelLike,
    max_iterations: int = 3,
) -> LoopAgent:
    """Create the iterative Draft -> Critic -> Refine loop with deterministic tools."""
    drafter = LlmAgent(
        name="meal_plan_drafter",
        model=model,
        description="Drafts a zero-waste meal plan using research outputs and saved preferences.",
        instruction=(
            "You draft or revise the household's meal plan.\n"
            "Available context:\n"
            "- Expiring items: {research_expiries?}\n"
            "- Candidate recipes: {research_recipes?}\n"
            "- Reference prices: {research_prices?}\n"
            "- Previous critic feedback (if any): {critic_feedback?}\n"
            "- Prioritized refiner checklist (if any): {refiner_notes?}\n\n"
            "Select recipe IDs ONLY from the verified synthetic catalog above for the requested "
            "number of days (default 2-3 days if unspecified, aiming for breakfast/lunch/dinner "
            "plus optional snack). Prioritize rescuing expiring items and staying under budget.\n"
            "ALWAYS call `record_plan_recipes(recipe_ids=[...], days=...)` so downstream "
            "verification tools see the exact IDs. Output a clear day-by-day draft table."
        ),
        tools=[record_plan_recipes],
        output_key="current_meal_plan",
        before_model_callback=input_safety_before_model,
        before_tool_callback=allergen_safety_before_tool,
    )

    critic = LlmAgent(
        name="plan_critic",
        model=critic_model,
        description="Deterministically audits the drafted plan for allergens, budget, and macros.",
        instruction=(
            "You are a strict, deterministic meal-plan auditor.\n"
            "Inspect the current draft:\n{current_meal_plan?}\n"
            "Recorded recipe IDs: {draft_recipe_ids?} (days: {draft_days?})\n\n"
            "You MUST call all three verification tools using the recorded `recipe_ids`:\n"
            "1. `check_plan_allergens(recipe_ids=...)`\n"
            "2. `compute_grocery_diff(recipe_ids=...)`\n"
            "3. `analyze_meal_plan_nutrition(recipe_ids=..., days=...)`\n\n"
            "If `safe` is True AND `within_budget` is True AND there are no critical nutrition "
            "deficits, begin your response with `APPROVED:` and summarize the numbers.\n"
            "Otherwise, begin with `REVISE:` and list exact, actionable swaps (e.g. replace "
            "an over-budget recipe or allergen-containing recipe)."
        ),
        tools=[check_plan_allergens, compute_grocery_diff, analyze_meal_plan_nutrition],
        output_key="critic_feedback",
        before_model_callback=input_safety_before_model,
    )

    refiner = LlmAgent(
        name="plan_refiner",
        model=model,
        description="Exits the loop when approved or documents exact revision instructions.",
        instruction=(
            "Review the critic's verdict:\n{critic_feedback?}\n\n"
            "If the verdict starts with `APPROVED:`, call `exit_loop` immediately with a brief "
            "reason and confirm the plan is finalized.\n"
            "If the verdict starts with `REVISE:`, DO NOT call `exit_loop`. Instead, write a "
            "short, prioritized checklist of concrete recipe replacements for the next draft."
        ),
        tools=[exit_loop],
        output_key="refiner_notes",
        before_model_callback=input_safety_before_model,
    )

    return LoopAgent(
        name="meal_plan_refinement_loop",
        description="Iteratively drafts, audits, and refines a meal plan until approved or capped.",
        sub_agents=[drafter, critic, refiner],
        max_iterations=max_iterations,
    )

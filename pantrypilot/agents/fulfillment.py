"""Sequential fulfillment pipeline: shopping list + versioned artifact export."""

from __future__ import annotations

from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.models.base_llm import BaseLlm

from pantrypilot.callbacks.guardrails import input_safety_before_model
from pantrypilot.tools.grocery_tools import compute_grocery_diff
from pantrypilot.tools.memory_tools import save_meal_plan_artifact

ModelLike = str | BaseLlm


def build_fulfillment_agent(model: ModelLike) -> SequentialAgent:
    """Finalize the grocery list and save a versioned Markdown artifact."""
    shopping_builder = LlmAgent(
        name="shopping_list_builder",
        model=model,
        description="Computes the final itemized grocery list grouped by store aisle.",
        instruction=(
            "Given the approved plan:\n{current_meal_plan?}\n"
            "Recorded recipe IDs: {draft_recipe_ids?}\n\n"
            "Call `compute_grocery_diff` with the finalized `recipe_ids` to refresh "
            "`latest_grocery_list` and total cost. Produce a clean, aisle-grouped Markdown "
            "shopping list showing pack count, unit, estimated USD cost, and items already "
            "covered by the pantry."
        ),
        tools=[compute_grocery_diff],
        output_key="final_shopping_list",
        before_model_callback=input_safety_before_model,
    )

    artifact_publisher = LlmAgent(
        name="artifact_publisher",
        model=model,
        description="Exports the finalized meal plan and shopping list as a versioned ADK artifact.",
        instruction=(
            "Combine the finalized meal plan ({current_meal_plan?}), critic summary "
            "({critic_feedback?}), and shopping list ({final_shopping_list?}) into one "
            "polished Markdown document and persist it by calling "
            "`save_meal_plan_artifact(filename='meal_plan.md', content=..., mime_type='text/markdown')`.\n"
            "Then return a concise final reply for the user summarizing the plan, rescued "
            "expiring items, total estimated grocery cost, saved artifact version, and ask "
            "whether they would like to place the synthetic grocery order."
        ),
        tools=[save_meal_plan_artifact],
        output_key="published_summary",
        before_model_callback=input_safety_before_model,
    )

    return SequentialAgent(
        name="fulfillment_pipeline",
        description="Builds the final shopping list and publishes a versioned meal-plan artifact.",
        sub_agents=[shopping_builder, artifact_publisher],
    )

"""Orchestration control tools used inside LoopAgent refinement cycles."""

from __future__ import annotations

from typing import Any

from google.adk.tools import ToolContext


def exit_loop(
    tool_context: ToolContext, reason: str = "Plan approved by critic."
) -> dict[str, Any]:
    """Terminate the active LoopAgent when the meal plan passes all critic checks.

    Sets `tool_context.actions.escalate = True` so ADK exits the refinement loop
    cleanly without waiting for `max_iterations`.

    Args:
        reason: Concise explanation of why the loop is complete.

    Returns:
        Structured confirmation dictionary.
    """
    tool_context.actions.escalate = True
    tool_context.state["plan_approved"] = True
    tool_context.state["plan_approval_reason"] = reason
    return {"status": "ok", "escalated": True, "reason": reason}


def record_plan_recipes(
    tool_context: ToolContext,
    recipe_ids: list[str],
    days: int = 3,
) -> dict[str, Any]:
    """Store the current draft recipe IDs in session state for downstream verification.

    Args:
        recipe_ids: List of synthetic recipe IDs forming the active draft.
        days: Number of days covered by the draft.

    Returns:
        Structured dictionary echoing the saved IDs.
    """
    cleaned = [rid.strip() for rid in recipe_ids if rid.strip()]
    tool_context.state["draft_recipe_ids"] = cleaned
    tool_context.state["draft_days"] = max(1, days)
    return {"status": "ok", "recipe_ids": cleaned, "days": max(1, days)}

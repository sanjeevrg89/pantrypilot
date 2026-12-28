"""Top-level PantryPilot ADK agent hierarchy and `App` definition.

Exposes module-level `root_agent` and `app` so `adk web`, `adk run`, `adk eval`,
`server.py`, `a2a_server.py`, and Vertex AI Agent Engine discover them cleanly.
"""

from __future__ import annotations

from typing import Any

from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.apps.app import App, EventsCompactionConfig, ResumabilityConfig
from google.adk.models.base_llm import BaseLlm
from google.adk.plugins import BasePlugin, ReflectAndRetryToolPlugin
from google.adk.tools import AgentTool, preload_memory

from pantrypilot.agents.fulfillment import build_fulfillment_agent
from pantrypilot.agents.planning import build_planning_loop
from pantrypilot.agents.research import build_research_agent
from pantrypilot.agents.sub_agents import build_pantry_manager, build_preference_coach
from pantrypilot.callbacks.guardrails import (
    allergen_safety_before_tool,
    auto_save_session_to_memory,
    input_safety_before_model,
)
from pantrypilot.config import Settings, get_settings
from pantrypilot.observability.plugin import PantryPilotObservabilityPlugin
from pantrypilot.observability.telemetry import configure_telemetry
from pantrypilot.tools.grocery_tools import submit_grocery_order
from pantrypilot.tools.memory_tools import get_user_preferences

ModelLike = str | BaseLlm

ROOT_INSTRUCTION = """You are PantryPilot, a friendly, strictly synthetic zero-waste meal planner and grocery concierge.

Your job is to help households waste less food, respect every allergy and dietary preference, hit nutrition targets, and stay inside their weekly grocery budget.

Routing guidelines:
1. For pantry questions or stock edits (what's in stock, what expires soon, add/consume/remove items, full recipe steps), transfer to `pantry_manager`.
2. For updating or inspecting allergies, diets, household size, weekly budget, nutrition targets, or retrieving prior sessions/artifacts, transfer to `preference_coach`.
3. For creating a new meal plan (e.g. "plan 3 days of vegetarian dinners using expiring food"), delegate to the `meal_planning_pipeline` tool (an AgentTool running parallel research -> critic-refiner loop -> shopping list & artifact export).
4. For placing a synthetic grocery order after a plan is finalized, call `submit_grocery_order`. If the order exceeds the auto-approve threshold, the tool will pause for explicit human confirmation—explain the pending approval clearly.

Safety rules:
- Never ignore or bypass household allergies saved in `user:allergies`.
- All data and orders are strictly synthetic; never ask for real payment details or secrets.
- Always state clearly when referencing synthetic prices or demo inventory.
"""


def build_meal_planning_pipeline(
    *,
    model: ModelLike,
    critic_model: ModelLike,
    max_iterations: int,
) -> SequentialAgent:
    """Compose the full Research (Parallel) -> Plan (Loop) -> Fulfill (Sequential) workflow."""
    return SequentialAgent(
        name="meal_planning_pipeline",
        description=(
            "End-to-end zero-waste meal-planning workflow: runs parallel expiry/recipe/price "
            "research, iteratively drafts and critiques a plan for allergens/budget/macros, "
            "builds the itemized grocery list, and saves a versioned meal_plan.md artifact."
        ),
        sub_agents=[
            build_research_agent(model=model),
            build_planning_loop(
                model=model,
                critic_model=critic_model,
                max_iterations=max_iterations,
            ),
            build_fulfillment_agent(model=model),
        ],
    )


def build_root_agent(
    settings: Settings | None = None,
    *,
    model_override: ModelLike | None = None,
    critic_model_override: ModelLike | None = None,
) -> LlmAgent:
    """Construct the PantryPilot coordinator and all nested sub-agents."""
    cfg = settings or get_settings()
    model: ModelLike = model_override if model_override is not None else cfg.default_model
    critic_model: ModelLike = (
        critic_model_override if critic_model_override is not None else cfg.critic_model
    )

    pipeline = build_meal_planning_pipeline(
        model=model,
        critic_model=critic_model,
        max_iterations=cfg.max_plan_iterations,
    )
    pantry_manager = build_pantry_manager(model=model, settings=cfg)
    preference_coach = build_preference_coach(model=model)

    tools: list[Any] = [
        AgentTool(agent=pipeline),
        get_user_preferences,
        submit_grocery_order,
        preload_memory,
    ]

    return LlmAgent(
        name="pantrypilot_coordinator",
        model=model,
        description=(
            "Zero-waste meal planner and grocery concierge orchestrating pantry inventory, "
            "household preferences, parallel research, critic-refiner planning, and HITL ordering."
        ),
        instruction=ROOT_INSTRUCTION,
        tools=tools,
        sub_agents=[pantry_manager, preference_coach],
        before_model_callback=input_safety_before_model,
        before_tool_callback=allergen_safety_before_tool,
        after_agent_callback=auto_save_session_to_memory,
    )


def build_app(
    settings: Settings | None = None,
    *,
    model_override: ModelLike | None = None,
    critic_model_override: ModelLike | None = None,
    enable_compaction: bool = True,
    extra_plugins: list[BasePlugin] | None = None,
) -> App:
    """Wrap the root agent in an ADK `App` with compaction, caching, resumability, and plugins."""
    cfg = settings or get_settings()
    configure_telemetry(cfg)

    coordinator = build_root_agent(
        cfg,
        model_override=model_override,
        critic_model_override=critic_model_override,
    )

    plugins: list[BasePlugin] = [
        PantryPilotObservabilityPlugin(),
        ReflectAndRetryToolPlugin(
            max_retries=2,
            throw_exception_if_retry_exceeded=False,
        ),
    ]
    if extra_plugins:
        plugins.extend(extra_plugins)

    compaction_cfg = (
        EventsCompactionConfig(
            compaction_interval=cfg.compaction_interval,
            overlap_size=cfg.compaction_overlap,
        )
        if enable_compaction
        else None
    )

    cache_cfg = (
        ContextCacheConfig(
            min_tokens=cfg.context_cache_min_tokens,
            ttl_seconds=cfg.context_cache_ttl_seconds,
        )
        if cfg.enable_context_cache
        else None
    )

    return App(
        name="pantrypilot",
        root_agent=coordinator,
        plugins=plugins,
        events_compaction_config=compaction_cfg,
        context_cache_config=cache_cfg,
        resumability_config=ResumabilityConfig(is_resumable=True),
    )


app: App = build_app()
root_agent: LlmAgent = app.root_agent  # type: ignore[assignment]

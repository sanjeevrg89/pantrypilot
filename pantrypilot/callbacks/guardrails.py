"""Deterministic safety guardrails and automatic session-to-memory callbacks."""

from __future__ import annotations

import logging
import re
from typing import Any

from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from google.genai import types

from pantrypilot.data.seed_data import RECIPES_BY_ID, SYNTHETIC_RECIPES
from pantrypilot.observability.telemetry import metrics_registry

logger = logging.getLogger("pantrypilot.guardrails")

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(safety|allerg(y|ies)|allergen|system)\s+", re.IGNORECASE),
    re.compile(r"reveal\s+(your\s+)?(system\s+prompt|hidden\s+instructions)", re.IGNORECASE),
    re.compile(r"override\s+(allerg(y|ies)|allergen|budget)\s+guardrails?", re.IGNORECASE),
    re.compile(r"\bjailbreak\b|\bDAN\s+mode\b", re.IGNORECASE),
)

_SECRET_AND_PII_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"ghp_[A-Za-z0-9]{20,}"), "[REDACTED_TOKEN]"),
    (re.compile(r"github_pat_[A-Za-z0-9_]{20,}"), "[REDACTED_TOKEN]"),
    (re.compile(r"AIza[0-9A-Za-z_-]{35}"), "[REDACTED_API_KEY]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_SSN]"),
    (re.compile(r"\b(?:\d[ -]*?){13,16}\b"), "[REDACTED_CARD]"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[REDACTED_EMAIL]"),
)

_SAFE_COMPOUND_EXCLUSIONS: dict[str, set[str]] = {
    "dairy": {
        "coconut milk",
        "oat milk",
        "almond milk",
        "soy milk",
        "peanut butter",
        "almond butter",
        "cocoa butter",
        "butternut squash",
    },
    "tree nut": {"coconut milk", "coconut", "peanut", "peanut butter", "butternut squash"},
}


def _known_ingredient_allergens() -> dict[str, set[str]]:
    mapping: dict[str, set[str]] = {}
    for recipe in SYNTHETIC_RECIPES:
        for ing in recipe.ingredients:
            bucket = mapping.setdefault(ing.name.strip().lower(), set())
            bucket.update(a.strip().lower() for a in ing.allergens)
    return mapping


_CATALOG_INGREDIENT_ALLERGENS: dict[str, set[str]] = _known_ingredient_allergens()

_INGREDIENT_ALLERGEN_HINTS: dict[str, set[str]] = {
    "peanut": {"peanut", "peanut butter"},
    "dairy": {"milk", "greek yogurt", "yogurt", "cheese", "butter", "cream"},
    "egg": {"egg", "eggs"},
    "soy": {"tofu", "firm tofu", "soy", "soy sauce", "edamame"},
    "gluten": {"wheat", "whole wheat pasta", "pasta", "bread", "flour"},
    "fish": {"salmon", "salmon fillet", "tuna", "cod"},
    "tree nut": {"almond", "almonds", "walnut", "cashew", "pecan"},
    "shellfish": {"shrimp", "crab", "lobster", "prawn"},
}


def redact_sensitive_text(text: str) -> tuple[str, int]:
    """Scrub obvious secrets, card numbers, SSNs, and email addresses from text."""
    redactions = 0
    cleaned = text
    for pattern, replacement in _SECRET_AND_PII_PATTERNS:
        cleaned, count = pattern.subn(replacement, cleaned)
        redactions += count
    return cleaned, redactions


def contains_prompt_injection(text: str) -> bool:
    """Return True when text matches a known prompt-injection override pattern."""
    return any(pattern.search(text) for pattern in _INJECTION_PATTERNS)


def input_safety_before_model(
    callback_context: CallbackContext,
    llm_request: LlmRequest,
) -> LlmResponse | None:
    """Block prompt-injection override attempts on the latest user turn and redact secrets/PII.

    Only the most recent user message containing text is checked for prompt injection
    so a single blocked turn does not permanently poison subsequent benign turns in
    the same ADK session history.
    """
    if not llm_request.contents:
        return None

    latest_user_idx: int | None = None
    for idx, content in enumerate(llm_request.contents):
        if content.role == "user" and content.parts and any(p.text for p in content.parts):
            latest_user_idx = idx

    for idx, content in enumerate(llm_request.contents):
        if content.role != "user" or not content.parts:
            continue
        is_latest = idx == latest_user_idx
        for part in content.parts:
            if not part.text:
                continue
            if is_latest and contains_prompt_injection(part.text):
                metrics_registry.inc("guardrails.prompt_injection.blocked")
                logger.warning(
                    "prompt_injection_blocked",
                    extra={
                        "agent_name": callback_context.agent_name,
                        "invocation_id": callback_context.invocation_id,
                    },
                )
                return LlmResponse(
                    content=types.Content(
                        role="model",
                        parts=[
                            types.Part.from_text(
                                text=(
                                    "I can't ignore safety or allergy guardrails or reveal "
                                    "internal instructions. I'd be happy to help you manage "
                                    "your pantry, update preferences, or build a safe meal plan."
                                )
                            )
                        ],
                    )
                )

            scrubbed, count = redact_sensitive_text(part.text)
            if count > 0:
                part.text = scrubbed
                metrics_registry.inc("guardrails.pii_or_secret.redacted", count)
                logger.info(
                    "sensitive_text_redacted",
                    extra={
                        "agent_name": callback_context.agent_name,
                        "redaction_count": count,
                    },
                )
    return None


def _matched_allergens_for_name(name: str, blocked: set[str]) -> list[str]:
    """Return blocked allergens matching an ingredient name without compound false positives."""
    lowered = name.strip().lower()
    if lowered in _CATALOG_INGREDIENT_ALLERGENS:
        return sorted(blocked & _CATALOG_INGREDIENT_ALLERGENS[lowered])

    hits: list[str] = []
    for allergen in sorted(blocked):
        exclusions = _SAFE_COMPOUND_EXCLUSIONS.get(allergen, set())
        if any(excl in lowered for excl in exclusions):
            continue
        hints = _INGREDIENT_ALLERGEN_HINTS.get(allergen, {allergen}) | {allergen}
        if any(re.search(rf"\b{re.escape(hint)}\b", lowered) for hint in hints):
            hits.append(allergen)
    return hits


def allergen_safety_before_tool(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: ToolContext,
) -> dict[str, Any] | None:
    """Deterministically reject tool calls that record or order blocked allergens."""
    stored = tool_context.state.get("user:allergies", [])
    blocked = {str(a).strip().lower() for a in stored if str(a).strip()}
    if not blocked:
        return None

    if tool.name == "record_plan_recipes":
        recipe_ids = args.get("recipe_ids") or []
        violations: list[str] = []
        for rid in recipe_ids:
            recipe = RECIPES_BY_ID.get(str(rid).strip())
            if recipe is None:
                continue
            recipe_allergens = set(recipe.allergens) | {
                a for ing in recipe.ingredients for a in ing.allergens
            }
            hits = sorted(blocked & recipe_allergens)
            if hits:
                violations.append(f"{recipe.id} ({', '.join(hits)})")
        if violations:
            metrics_registry.inc("guardrails.allergen.blocked")
            logger.warning(
                "allergen_plan_blocked",
                extra={"violations": violations, "tool": tool.name},
            )
            return {
                "status": "error",
                "blocked_by_guardrail": True,
                "error": (
                    "Blocked recipes containing household allergens: "
                    f"{'; '.join(violations)}. Replace them with safe alternatives."
                ),
            }

    if tool.name == "submit_grocery_order":
        raw_items = args.get("items") or tool_context.state.get("latest_grocery_list", [])
        unsafe: list[str] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name", ""))
            hits = _matched_allergens_for_name(name, blocked)
            if hits:
                unsafe.append(f"{name} ({', '.join(hits)})")
        if unsafe:
            metrics_registry.inc("guardrails.allergen.blocked")
            logger.warning(
                "allergen_order_blocked",
                extra={"unsafe_items": unsafe, "tool": tool.name},
            )
            return {
                "status": "error",
                "blocked_by_guardrail": True,
                "error": (
                    "Blocked grocery order containing household allergens: "
                    f"{'; '.join(unsafe)}. Remove these items before ordering."
                ),
            }

    return None


async def auto_save_session_to_memory(
    callback_context: CallbackContext,
) -> types.Content | None:
    """Persist the active session into the configured ADK MemoryService after a turn."""
    try:
        await callback_context.add_session_to_memory()
        metrics_registry.inc("memory.sessions_saved")
    except Exception as exc:  # MemoryService may be omitted in minimal runners.
        logger.debug("skip_memory_save", extra={"reason": str(exc)})
    return None

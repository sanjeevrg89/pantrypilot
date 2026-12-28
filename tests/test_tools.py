"""Unit tests for all PantryPilot FunctionTools and HITL confirmation flows."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pantrypilot.config import Settings
from pantrypilot.tools.grocery_tools import (
    compute_grocery_diff,
    lookup_ingredient_prices,
    submit_grocery_order,
)
from pantrypilot.tools.memory_tools import (
    get_user_preferences,
    load_meal_plan_artifact,
    save_meal_plan_artifact,
    update_user_preferences,
)
from pantrypilot.tools.nutrition_tools import analyze_meal_plan_nutrition
from pantrypilot.tools.pantry_tools import (
    add_or_update_pantry_item,
    consume_pantry_item,
    get_expiring_items,
    list_pantry_items,
    remove_pantry_item,
)
from pantrypilot.tools.recipe_tools import (
    check_plan_allergens,
    get_recipe_details,
    search_recipes,
)
from pantrypilot.tools.workflow_tools import exit_loop, record_plan_recipes


@dataclass
class _Actions:
    escalate: bool = False


@dataclass
class _Confirm:
    confirmed: bool


@dataclass
class _FakeToolContext:
    state: dict[str, Any] = field(default_factory=dict)
    actions: _Actions = field(default_factory=_Actions)
    tool_confirmation: _Confirm | None = None
    requested: list[dict[str, Any]] = field(default_factory=list)
    artifacts: dict[str, list[Any]] = field(default_factory=dict)

    def request_confirmation(self, *, hint: str, payload: dict[str, Any]) -> None:
        self.requested.append({"hint": hint, "payload": payload})

    async def save_artifact(self, *, filename: str, artifact: Any) -> int:
        versions = self.artifacts.setdefault(filename, [])
        versions.append(artifact)
        return len(versions) - 1

    async def load_artifact(self, *, filename: str, version: int | None = None) -> Any:
        versions = self.artifacts.get(filename)
        if not versions:
            return None
        return versions[-1] if version is None else versions[version]


def test_pantry_tools_roundtrip(isolated_env: Settings) -> None:
    ctx = _FakeToolContext()
    listed = list_pantry_items(ctx)  # type: ignore[arg-type]
    assert listed["status"] == "ok"
    assert ctx.state["temp:last_pantry_count"] == listed["count"]

    exp = get_expiring_items(ctx, within_days=3)  # type: ignore[arg-type]
    assert exp["status"] == "ok"
    assert exp["count"] >= 3
    assert get_expiring_items(ctx, within_days=-1)["status"] == "error"

    added = add_or_update_pantry_item("zucchini", 3, "count", expires_in_days=5, category="produce")
    assert added["status"] == "ok"
    assert add_or_update_pantry_item("bad", -2, "g")["status"] == "error"

    used = consume_pantry_item("zucchini", 1)
    assert used["status"] == "ok" and used["item"]["quantity"] == 2
    assert consume_pantry_item("zucchini", 0)["status"] == "error"
    assert consume_pantry_item("unicorn", 1)["status"] == "error"

    assert remove_pantry_item("zucchini")["status"] == "ok"
    assert remove_pantry_item("zucchini")["status"] == "error"


def test_recipe_search_merges_saved_allergies(isolated_env: Settings) -> None:
    ctx = _FakeToolContext(
        state={
            "user:allergies": ["peanut", "dairy"],
            "user:dietary_preferences": ["vegetarian"],
        }
    )
    res = search_recipes(ctx)  # type: ignore[arg-type]
    assert res["status"] == "ok"
    assert res["count"] > 0
    for recipe in res["recipes"]:
        assert "peanut" not in recipe["allergens"]
        assert "dairy" not in recipe["allergens"]
        assert "vegetarian" in recipe["diet_tags"]

    audit = check_plan_allergens(
        ctx,  # type: ignore[arg-type]
        ["rec_peanut_banana_oats", "rec_cinnamon_apple_oats", "rec_missing"],
    )
    assert audit["safe"] is False
    assert len(audit["violations"]) == 1
    assert audit["unknown_recipe_ids"] == ["rec_missing"]

    assert get_recipe_details("rec_cinnamon_apple_oats")["status"] == "ok"
    assert get_recipe_details("does_not_exist")["status"] == "error"


def test_nutrition_analysis(isolated_env: Settings) -> None:
    ctx = _FakeToolContext(
        state={"user:daily_calorie_target": 1800, "user:daily_protein_min_g": 70}
    )
    res = analyze_meal_plan_nutrition(
        ctx,  # type: ignore[arg-type]
        [
            "rec_spinach_tomato_egg_skillet",
            "rec_lemon_chicken_spinach_bowl",
            "rec_garlic_tomato_chickpea_pasta",
        ],
        days=1,
    )
    assert res["status"] == "ok"
    assert res["within_targets"] is True
    assert res["daily_average"]["calories"] == 340 + 590 + 610
    assert res["expiry_rescue_score"] > 0.0

    low = analyze_meal_plan_nutrition(ctx, ["rec_hummus_pepper_sticks"], days=1)  # type: ignore[arg-type]
    assert low["within_targets"] is False
    assert low["issues"]
    assert analyze_meal_plan_nutrition(ctx, [], days=1)["status"] == "error"


def test_grocery_diff_and_hitl_confirmation(isolated_env: Settings) -> None:
    ctx = _FakeToolContext(state={"user:weekly_budget_usd": 40.0, "user:household_size": 2})

    # Low-cost plan auto-confirms below $35 threshold
    small = compute_grocery_diff(ctx, ["rec_mediterranean_chickpea_salad"])  # type: ignore[arg-type]
    assert small["status"] == "ok"
    assert small["within_budget"] is True
    assert small["requires_human_confirmation"] is False
    auto_order = submit_grocery_order(ctx)  # type: ignore[arg-type]
    assert auto_order["status"] == "ok"
    assert auto_order["order"]["status"] == "confirmed"

    # High-cost plan pauses for HITL confirmation
    big = compute_grocery_diff(ctx, ["rec_truffle_steak_premium"])  # type: ignore[arg-type]
    assert big["within_budget"] is False
    assert big["requires_human_confirmation"] is True

    paused = submit_grocery_order(ctx)  # type: ignore[arg-type]
    assert paused["status"] == "pending_confirmation"
    assert len(ctx.requested) == 1

    # Rejection creates cancelled order
    ctx.tool_confirmation = _Confirm(confirmed=False)
    rejected = submit_grocery_order(ctx)  # type: ignore[arg-type]
    assert rejected["status"] == "cancelled"

    # Approval creates confirmed order
    ctx.tool_confirmation = _Confirm(confirmed=True)
    approved = submit_grocery_order(ctx)  # type: ignore[arg-type]
    assert approved["status"] == "ok"
    assert approved["order"]["requires_confirmation"] is True

    prices = lookup_ingredient_prices(["blueberries", "mystery_spice"])
    assert prices["prices"]["blueberries"]["found"] is True
    assert prices["prices"]["mystery_spice"]["found"] is False


async def test_preferences_artifacts_and_workflow_tools(isolated_env: Settings) -> None:
    ctx = _FakeToolContext()
    updated = update_user_preferences(
        ctx,  # type: ignore[arg-type]
        allergies=["Peanut", "peanut", " Dairy "],
        weekly_budget_usd=55.0,
        household_size=3,
    )
    assert updated["status"] == "ok"
    assert ctx.state["user:allergies"] == ["dairy", "peanut"]
    assert get_user_preferences(ctx)["preferences"]["household_size"] == 3  # type: ignore[arg-type]
    assert update_user_preferences(ctx, household_size=99)["status"] == "error"  # type: ignore[arg-type]

    assert (await save_meal_plan_artifact(ctx, "../evil.md", "hi"))["status"] == "error"  # type: ignore[arg-type]
    v0 = await save_meal_plan_artifact(ctx, "meal_plan.md", "# Draft v1")  # type: ignore[arg-type]
    v1 = await save_meal_plan_artifact(ctx, "meal_plan.md", "# Draft v2")  # type: ignore[arg-type]
    assert v0["version"] == 0 and v1["version"] == 1
    loaded = await load_meal_plan_artifact(ctx, "meal_plan.md")  # type: ignore[arg-type]
    assert loaded["content"] == "# Draft v2"

    record_plan_recipes(ctx, ["rec_cinnamon_apple_oats"], days=2)  # type: ignore[arg-type]
    assert ctx.state["draft_recipe_ids"] == ["rec_cinnamon_apple_oats"]

    exited = exit_loop(ctx, reason="Looks great")  # type: ignore[arg-type]
    assert exited["escalated"] is True
    assert ctx.actions.escalate is True

"""Strict Pydantic v2 domain models and tool schemas for PantryPilot."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class PantryItem(BaseModel):
    """A single ingredient stored in the household pantry."""

    id: int | None = None
    name: str = Field(..., min_length=1, max_length=80)
    category: Literal[
        "produce",
        "dairy",
        "protein",
        "grains",
        "canned",
        "spices",
        "bakery",
        "frozen",
        "other",
    ] = "other"
    quantity: float = Field(..., ge=0.0)
    unit: str = Field(..., min_length=1, max_length=24)
    expires_on: date
    allergens: list[str] = Field(default_factory=list)
    updated_at: datetime | None = None

    @field_validator("name", "unit")
    @classmethod
    def _normalize_text(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("allergens")
    @classmethod
    def _normalize_allergens(cls, values: list[str]) -> list[str]:
        return sorted({v.strip().lower() for v in values if v.strip()})


class RecipeIngredient(BaseModel):
    """Required ingredient quantity for one full batch of a recipe."""

    name: str
    quantity: float = Field(..., gt=0.0)
    unit: str
    allergens: list[str] = Field(default_factory=list)


class NutritionPerServing(BaseModel):
    """Macronutrient breakdown per serving."""

    calories: int = Field(..., ge=0)
    protein_g: float = Field(..., ge=0.0)
    carbs_g: float = Field(..., ge=0.0)
    fat_g: float = Field(..., ge=0.0)
    fiber_g: float = Field(default=0.0, ge=0.0)


class Recipe(BaseModel):
    """A synthetic catalog recipe with dietary and allergen metadata."""

    id: str
    title: str
    meal_type: Literal["breakfast", "lunch", "dinner", "snack"]
    servings: int = Field(..., ge=1)
    prep_minutes: int = Field(..., ge=1)
    diet_tags: list[str] = Field(default_factory=list)
    allergens: list[str] = Field(default_factory=list)
    ingredients: list[RecipeIngredient]
    nutrition: NutritionPerServing
    summary: str
    steps: list[str] = Field(default_factory=list)


class CatalogPrice(BaseModel):
    """Synthetic grocery store reference price."""

    name: str
    unit: str
    pack_size: float = Field(..., gt=0.0)
    price_usd: float = Field(..., ge=0.0)
    category: str = "other"


class UserPreferences(BaseModel):
    """Long-lived household profile stored in ADK `user:` session state."""

    household_size: int = Field(default=2, ge=1, le=12)
    dietary_preferences: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    disliked_ingredients: list[str] = Field(default_factory=list)
    weekly_budget_usd: float = Field(default=75.0, gt=0.0, le=2000.0)
    daily_calorie_target: int = Field(default=2000, ge=1000, le=6000)
    daily_protein_min_g: int = Field(default=75, ge=20, le=400)
    max_prep_minutes: int = Field(default=45, ge=5, le=240)

    @field_validator("dietary_preferences", "allergies", "disliked_ingredients")
    @classmethod
    def _normalize_tags(cls, values: list[str]) -> list[str]:
        return sorted({v.strip().lower() for v in values if v.strip()})


class PlannedMeal(BaseModel):
    """A single scheduled meal slot inside a meal plan."""

    day: str
    meal_type: Literal["breakfast", "lunch", "dinner", "snack"]
    recipe_id: str
    recipe_title: str
    servings: int = Field(default=2, ge=1)


class GroceryLineItem(BaseModel):
    """A single item missing from the pantry that needs to be bought."""

    name: str
    missing_quantity: float = Field(..., gt=0.0)
    unit: str
    packs_to_buy: int = Field(..., ge=1)
    pack_size: float = Field(..., gt=0.0)
    unit_pack_price_usd: float = Field(..., ge=0.0)
    estimated_cost_usd: float = Field(..., ge=0.0)
    category: str = "other"


class CriticReport(BaseModel):
    """Structured output emitted by PlanCriticAgent in the refinement loop."""

    approved: bool
    allergen_violations: list[str] = Field(default_factory=list)
    budget_violation: str | None = None
    nutrition_issues: list[str] = Field(default_factory=list)
    expiry_rescue_score: float = Field(default=0.0, ge=0.0, le=1.0)
    estimated_grocery_total_usd: float = Field(default=0.0, ge=0.0)
    actionable_feedback: list[str] = Field(default_factory=list)


class GroceryOrder(BaseModel):
    """Synthetic grocery order persisted after confirmation or auto-approval."""

    order_id: str
    user_id: str
    status: Literal["confirmed", "cancelled", "pending_confirmation"]
    total_usd: float = Field(..., ge=0.0)
    items: list[GroceryLineItem] = Field(default_factory=list)
    requires_confirmation: bool = False
    created_at: datetime | None = None

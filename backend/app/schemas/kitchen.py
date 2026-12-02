"""Recipes, pantry, grocery lists and meal plans."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import Field, model_validator

from app.schemas.common import Confidence, MealPeriod, Nutrients, ResponseSchema, Schema


class RecipeSummary(ResponseSchema):
    id: uuid.UUID
    title: str
    cuisine: str | None
    diet_type: str
    servings: float
    prep_minutes: int
    cook_minutes: int
    total_minutes: int
    meal_periods: list[str]
    nutrients_per_serving: Nutrients
    confidence: Confidence
    data_source: str
    pantry_match: float
    safety_verdict: Literal["exclude", "warn", "ok"]
    safety_notes: list[str]


class RecipeIngredientOut(ResponseSchema):
    food_id: uuid.UUID
    name: str
    grams: float
    note: str | None
    in_pantry: bool


class RecipeDetail(RecipeSummary):
    base_servings: int
    equipment: list[str]
    steps: list[str]
    ingredients: list[RecipeIngredientOut]


class RecipeLogIn(Schema):
    servings: float = Field(default=1, gt=0, le=20)
    meal_period: MealPeriod | None = None


class PantryIn(Schema):
    food_id: uuid.UUID | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200)
    quantity: float | None = Field(default=None, ge=0, le=100000)
    unit: str | None = Field(default=None, max_length=16)
    expires_on: date | None = None

    @model_validator(mode="after")
    def _named(self) -> PantryIn:
        if self.food_id is None and not (self.name and self.name.strip()):
            raise ValueError("provide food_id or name")
        return self


class PantryPatch(Schema):
    food_id: uuid.UUID | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200)
    quantity: float | None = Field(default=None, ge=0, le=100000)
    unit: str | None = Field(default=None, max_length=16)
    expires_on: date | None = None


class PantryOut(ResponseSchema):
    id: uuid.UUID
    food_id: uuid.UUID | None
    name: str
    quantity: float | None
    unit: str | None
    expires_on: date | None


class GroceryItemIn(Schema):
    name: str = Field(min_length=1, max_length=200)
    quantity: float | None = Field(default=None, ge=0, le=100000)
    unit: str | None = Field(default=None, max_length=16)


class GroceryListIn(Schema):
    title: str = Field(min_length=1, max_length=200)
    items: list[GroceryItemIn] = Field(default_factory=list, max_length=200)


class FromRecipeIn(Schema):
    servings: float | None = Field(default=None, gt=0, le=100)


class GroceryItemPatch(Schema):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    quantity: float | None = Field(default=None, ge=0, le=100000)
    unit: str | None = Field(default=None, max_length=16)
    checked: bool | None = None


class GroceryItemOut(ResponseSchema):
    id: uuid.UUID
    food_id: uuid.UUID | None
    name: str
    quantity: float | None
    unit: str | None
    checked: bool


class GroceryListOut(ResponseSchema):
    id: uuid.UUID
    title: str
    created_at: datetime
    items: list[GroceryItemOut]


class MealPlanIn(Schema):
    week_start: date


class MealPlanItemOut(ResponseSchema):
    id: uuid.UUID
    date: date
    meal_period: MealPeriod
    recipe_id: uuid.UUID | None
    food_id: uuid.UUID | None
    name: str
    servings: float
    details: dict[str, Any]


class MealPlanOut(ResponseSchema):
    id: uuid.UUID
    week_start: date
    status: str
    notes: list[str]
    items: list[MealPlanItemOut]
    created_at: datetime

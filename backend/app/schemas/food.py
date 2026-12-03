from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import Field, model_validator

from app.schemas.common import Confidence, MealPeriod, Nutrients, NutrientsIn, ResponseSchema, Schema
from app.schemas.targets import NutritionTargetOut


class ServingOut(ResponseSchema):
    unit: str
    label: str
    grams: float


class FoodSummary(ResponseSchema):
    id: uuid.UUID
    name: str
    category: str
    cuisine: str | None
    diet_type: str
    state: str
    per_100g: Nutrients
    confidence: Confidence
    data_source: str
    default_serving: ServingOut | None


class AllergenOut(ResponseSchema):
    allergen_code: str
    presence: Literal["contains", "may_contain"]


class IngredientOut(ResponseSchema):
    ingredient_name: str
    ingredient_food_id: uuid.UUID | None
    grams: float | None


class FoodDetail(FoodSummary):
    servings: list[ServingOut]
    aliases: list[str]
    allergens: list[AllergenOut]
    allergen_status: Literal["declared", "unknown"]
    ingredients: list[IngredientOut]
    sodium_mg_100g: float | None
    sugar_100g: float | None
    source_ref: str | None
    verified_at: datetime | None


# ------------------------------------------------------------------ logs

Place = Literal["home", "shop", "restaurant"]
LogStatus = Literal["draft", "confirmed"]
LogUnit = Literal["piece", "katori", "cup", "tbsp", "tsp", "plate", "bowl", "glass", "slice", "g", "ml"]


class FoodLogCreate(Schema):
    food_id: uuid.UUID | None = None
    custom_name: str | None = Field(default=None, min_length=1, max_length=200)
    custom_nutrients: NutrientsIn | None = None
    meal_period: MealPeriod | None = None
    consumed_at: datetime | None = None
    quantity: float = Field(gt=0, le=100000)
    unit: LogUnit
    consumed_fraction: float = Field(default=1.0, ge=0, le=1)
    status: LogStatus = "confirmed"
    source: Literal["manual", "ai_text", "photo", "receipt", "voice", "barcode"] = "manual"
    place: Place | None = None  # where the food came from

    @model_validator(mode="after")
    def _food_or_custom(self) -> FoodLogCreate:
        if self.food_id is None and not (self.custom_name and self.custom_nutrients):
            raise ValueError("provide food_id, or custom_name with custom_nutrients")
        if self.food_id is not None and (self.custom_name or self.custom_nutrients):
            raise ValueError("food_id cannot be combined with custom_name/custom_nutrients")
        return self


class FoodLogPatch(Schema):
    quantity: float | None = Field(default=None, gt=0, le=100000)
    unit: LogUnit | None = None
    consumed_fraction: float | None = Field(default=None, ge=0, le=1)
    meal_period: MealPeriod | None = None
    status: LogStatus | None = None


class RepeatIn(Schema):
    source_date: date
    meal_period: MealPeriod


class HealthAlert(ResponseSchema):
    kind: Literal["salt", "sugar", "fat", "energy"]
    issue: str
    risk: str
    tip: str


class FoodLogOut(ResponseSchema):
    id: uuid.UUID
    food_id: uuid.UUID | None
    name: str
    custom_name: str | None
    meal_period: str
    consumed_at: datetime
    local_date: date
    quantity: float
    unit: str
    grams: float | None
    serving_label: str | None
    consumed_fraction: float
    source: str
    status: LogStatus
    nutrients: Nutrients
    confidence: Confidence
    data_source: str | None
    place: Place | None = None
    health_alerts: list[HealthAlert] = []  # filled when food is logged
    created_at: datetime
    updated_at: datetime


class Uncertainty(ResponseSchema):
    estimated_share: float
    unknown_items: int


class FoodImage(ResponseSchema):
    url: str
    source_url: str
    author: str
    licence: str


class FoodImageOut(ResponseSchema):
    image: FoodImage | None
    retry: bool
    similar: bool = False  # the photo shows a similar food, not this one


class DailyLedger(ResponseSchema):
    local_date: date
    timezone: str
    target: NutritionTargetOut | None
    consumed: Nutrients
    remaining: Nutrients
    percent: Nutrients
    water_ml: float
    current_meal_period: str | None
    remaining_meal_periods: list[str]
    missed_meal_periods: list[str]
    uncertainty: Uncertainty
    guidance: list[str]
    health_alerts: list[HealthAlert] = []
    logs_count: int


# ------------------------------------------------------------------ water / metrics


class WaterIn(Schema):
    amount_ml: int = Field(gt=0, le=5000)
    logged_at: datetime | None = None


class WaterLogOut(ResponseSchema):
    id: uuid.UUID
    amount_ml: int
    logged_at: datetime
    local_date: date


class WaterDay(ResponseSchema):
    local_date: date
    total_ml: int
    target_ml: float | None
    items: list[WaterLogOut]


class BodyMetricIn(Schema):
    weight_kg: float | None = Field(default=None, ge=20, le=400)
    steps: int | None = Field(default=None, ge=0, le=200000)
    active_minutes: int | None = Field(default=None, ge=0, le=1440)
    recorded_at: datetime | None = None

    @model_validator(mode="after")
    def _at_least_one(self) -> BodyMetricIn:
        if self.weight_kg is None and self.steps is None and self.active_minutes is None:
            raise ValueError("provide at least one of weight_kg, steps, active_minutes")
        return self


class BodyMetricOut(ResponseSchema):
    id: uuid.UUID
    recorded_at: datetime
    weight_kg: float | None
    steps: int | None
    active_minutes: int | None


class ParseTextIn(Schema):
    text: str = Field(min_length=1, max_length=1000)


class ParseImageIn(Schema):
    image_base64: str = Field(min_length=4, max_length=4_200_000, repr=False)
    media_type: Literal["image/jpeg", "image/png", "image/webp"]
    kind: Literal["meal", "receipt"] = "meal"
    consent: bool = False


class ImageStatus(ResponseSchema):
    available: bool


class FoodLogDraft(ResponseSchema):
    food_id: uuid.UUID
    name: str
    quantity: float
    unit: str
    serving_label: str | None
    grams: float | None
    nutrients: Nutrients
    confidence: Confidence
    data_source: str
    meal_period: str
    source_text: str
    warnings: list[str]
    status: Literal["draft"] = "draft"


class ParseTextOut(ResponseSchema):
    drafts: list[FoodLogDraft]
    unmatched: list[str]

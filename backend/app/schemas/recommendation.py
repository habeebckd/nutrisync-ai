from __future__ import annotations

import uuid
from typing import Literal

from app.schemas.common import Confidence, Nutrients, ResponseSchema


class RecoServing(ResponseSchema):
    label: str
    grams: float | None


class Recommendation(ResponseSchema):
    food_id: uuid.UUID | None
    recipe_id: uuid.UUID | None
    name: str
    mode: Literal["order", "cook", "log"]
    serving: RecoServing
    nutrients: Nutrients
    confidence: Confidence
    data_source: str
    score: float
    reasons: list[str]
    warnings: list[str]
    price_inr: float | None
    provider: str | None
    availability: Literal["available", "unknown", "unavailable"]
    is_mock: bool
    external_item_id: str | None = None


class RecommendationResponse(ResponseSchema):
    meal_period: str
    remaining: Nutrients
    supervision_notice: str | None
    items: list[Recommendation]
    excluded_count: int
    weights: dict[str, float]

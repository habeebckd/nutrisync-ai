"""Admin schemas. No health data and no user names or emails in any response."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import Field, model_validator

from app.schemas.common import AllergenCode, Confidence, DietType, ResponseSchema, Schema

FoodState = Literal["raw", "cooked", "packaged", "prepared"]


class AllergenIn(Schema):
    allergen_code: AllergenCode
    presence: Literal["contains", "may_contain"] = "contains"


class AdminFoodPatch(Schema):
    id: uuid.UUID | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, min_length=1, max_length=50)
    cuisine: str | None = Field(default=None, max_length=50)
    diet_type: DietType | None = None
    state: FoodState | None = None
    kcal_100g: float | None = Field(default=None, ge=0, le=900)
    protein_100g: float | None = Field(default=None, ge=0, le=100)
    carbs_100g: float | None = Field(default=None, ge=0, le=100)
    fat_100g: float | None = Field(default=None, ge=0, le=100)
    fibre_100g: float | None = Field(default=None, ge=0, le=100)
    sodium_mg_100g: float | None = Field(default=None, ge=0, le=50000)
    sugar_100g: float | None = Field(default=None, ge=0, le=100)
    data_source: str | None = Field(default=None, min_length=1, max_length=64)
    source_ref: str | None = Field(default=None, max_length=500)
    confidence: Confidence | None = None
    allergens: list[AllergenIn] | None = Field(default=None, max_length=14)
    allergen_status: Literal["declared", "unknown"] | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def _allergens_once(self) -> AdminFoodPatch:
        codes = [a.allergen_code for a in self.allergens or []]
        if len(set(codes)) != len(codes):
            raise ValueError("each allergen_code may appear only once")
        return self


class AdminFoodIn(AdminFoodPatch):
    name: str = Field(min_length=1, max_length=200)
    diet_type: DietType


class AdminAllergenOut(ResponseSchema):
    allergen_code: str
    presence: str


class AdminFoodOut(ResponseSchema):
    id: uuid.UUID
    name: str
    slug: str
    category: str
    cuisine: str | None
    diet_type: str
    state: str
    kcal_100g: float | None
    protein_100g: float | None
    carbs_100g: float | None
    fat_100g: float | None
    fibre_100g: float | None
    sodium_mg_100g: float | None
    sugar_100g: float | None
    data_source: str
    source_ref: str | None
    confidence: Confidence
    allergens: list[AdminAllergenOut]
    allergen_status: str
    verified_at: datetime | None
    is_active: bool


class RuleTrigger(Schema):
    food_terms: list[str] = Field(min_length=1, max_length=100)
    medication_terms: list[str] = Field(default_factory=list, max_length=100)
    condition_terms: list[str] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def _non_empty_terms(self) -> RuleTrigger:
        for terms in (self.food_terms, self.medication_terms, self.condition_terms):
            if any(not t.strip() or len(t) > 100 for t in terms):
                raise ValueError("terms must be 1-100 characters")
        return self


class SafetyRuleIn(Schema):
    rule_type: Literal["food_medication", "condition", "escalation"]
    trigger: RuleTrigger
    effect: Literal["exclude", "warn", "escalate"]
    message: str = Field(min_length=1, max_length=1000)
    source: str = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def _person_terms(self) -> SafetyRuleIn:
        # Without these terms the engine would apply the rule to every user.
        if self.rule_type == "food_medication" and not self.trigger.medication_terms:
            raise ValueError("food_medication rules need medication_terms")
        if self.rule_type == "condition" and not self.trigger.condition_terms:
            raise ValueError("condition rules need condition_terms")
        return self


class SafetyRuleOut(ResponseSchema):
    id: uuid.UUID
    rule_type: str
    trigger: dict[str, Any]
    effect: str
    message: str
    source: str
    verified_at: datetime | None
    version: int
    status: str
    created_by: uuid.UUID | None
    approved_by: uuid.UUID | None
    approved_at: datetime | None
    created_at: datetime


class FeatureFlagIn(Schema):
    key: str = Field(pattern=r"^[a-z0-9_.-]{1,64}$")
    enabled: bool
    description: str | None = Field(default=None, max_length=500)


class FeatureFlagOut(ResponseSchema):
    key: str
    enabled: bool
    description: str | None
    updated_at: datetime


class AuditLogOut(ResponseSchema):
    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    action: str
    entity: str | None
    entity_id: str | None
    metadata: dict[str, Any]
    created_at: datetime


class AIUsageOut(ResponseSchema):
    id: uuid.UUID
    user_id: uuid.UUID | None
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    tool_calls: int
    created_at: datetime

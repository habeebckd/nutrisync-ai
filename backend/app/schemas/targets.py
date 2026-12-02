from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import Field

from app.schemas.common import ResponseSchema, Schema
from app.schemas.profile import ProfileOut


class NutritionTargetOut(ResponseSchema):
    id: uuid.UUID
    version: int
    formula: str
    effective_from: datetime
    bmr_kcal: float | None
    tdee_kcal: float | None
    energy_kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fibre_g: float
    water_ml: float
    restricted: bool
    restriction_reason: str | None
    assumptions: list[str]
    inputs: dict[str, Any]


class ProfessionalTargetIn(Schema):
    energy_kcal: float = Field(ge=800, le=6000)
    protein_g: float = Field(ge=0, le=400)
    carbs_g: float = Field(ge=0, le=900)
    fat_g: float = Field(ge=0, le=300)
    fibre_g: float = Field(ge=0, le=100)
    water_ml: float = Field(ge=500, le=8000)
    note: str | None = Field(default=None, max_length=500)


class OnboardingResult(ResponseSchema):
    profile: ProfileOut
    target: NutritionTargetOut

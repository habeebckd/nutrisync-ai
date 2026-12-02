from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Confidence = Literal["verified", "calculated", "estimated", "unknown"]
MealPeriod = Literal["breakfast", "mid_morning", "lunch", "evening_snack", "dinner", "late_night"]
DietType = Literal["veg", "vegan", "egg", "non_veg", "jain"]
AllergenCode = Literal[
    "milk",
    "egg",
    "peanut",
    "tree_nut",
    "soy",
    "wheat_gluten",
    "fish",
    "shellfish",
    "sesame",
    "mustard",
    "celery",
    "lupin",
    "sulphite",
    "mollusc",
]


class Schema(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")


class ResponseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Nutrients(ResponseSchema):
    kcal: float | None = None
    protein_g: float | None = None
    carbs_g: float | None = None
    fat_g: float | None = None
    fibre_g: float | None = None


class NutrientsIn(Schema):
    kcal: float | None = Field(default=None, ge=0, le=10000)
    protein_g: float | None = Field(default=None, ge=0, le=1000)
    carbs_g: float | None = Field(default=None, ge=0, le=2000)
    fat_g: float | None = Field(default=None, ge=0, le=1000)
    fibre_g: float | None = Field(default=None, ge=0, le=500)


class Page[T](ResponseSchema):
    items: list[T]
    page: int
    page_size: int
    total: int

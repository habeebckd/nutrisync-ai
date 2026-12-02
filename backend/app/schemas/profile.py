from __future__ import annotations

from datetime import date, datetime, time
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_serializer, field_validator

from app.schemas.common import AllergenCode, DietType, MealPeriod, ResponseSchema, Schema

ActivityLevel = Literal["sedentary", "light", "moderate", "active", "very_active"]
Goal = Literal["maintain", "healthy_eating", "lose_weight", "gain_muscle"]
Sex = Literal["male", "female"]
WorkSchedule = Literal["day", "night", "rotating", "flexible"]
Severity = Literal["allergy", "intolerance", "preference"]

_NAME_LIST = list[str]


def validate_timezone(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("unknown IANA timezone") from None
    return value


def _hhmm(value: time | None) -> str | None:
    return value.strftime("%H:%M") if value is not None else None


def _clean_names(values: list[str] | None) -> list[str] | None:
    if values is None:
        return None
    cleaned: list[str] = []
    for v in values:
        v = v.strip()
        if v and v.lower() not in (c.lower() for c in cleaned):
            cleaned.append(v[:100])
    return cleaned


class ProfileOut(ResponseSchema):
    birth_date: date | None = None
    sex_for_calculation: Sex | None = None
    height_cm: float | None = None
    weight_kg: float | None = None
    target_weight_kg: float | None = None
    activity_level: ActivityLevel | None = None
    exercise_days_per_week: int | None = None
    goal: Goal | None = None
    diet_type: DietType | None = None
    cuisines: list[str] = Field(default_factory=list)
    liked_foods: list[str] = Field(default_factory=list)
    disliked_foods: list[str] = Field(default_factory=list)
    timezone: str | None = None
    city: str | None = None
    budget_per_day_inr: float | None = None
    can_cook: bool | None = None
    cooking_time_minutes: int | None = None
    wake_time: time | None = None
    sleep_time: time | None = None
    work_schedule: WorkSchedule | None = None
    onboarding_step: str | None = None
    onboarding_completed: bool = False
    onboarding_completed_at: datetime | None = None

    @field_serializer("wake_time", "sleep_time")
    def _ser_time(self, value: time | None) -> str | None:
        return _hhmm(value)


class ProfilePatch(Schema):
    birth_date: date | None = None
    sex_for_calculation: Sex | None = None
    height_cm: float | None = Field(default=None, ge=50, le=272)
    weight_kg: float | None = Field(default=None, ge=20, le=400)
    target_weight_kg: float | None = Field(default=None, ge=20, le=400)
    activity_level: ActivityLevel | None = None
    exercise_days_per_week: int | None = Field(default=None, ge=0, le=7)
    goal: Goal | None = None
    diet_type: DietType | None = None
    cuisines: _NAME_LIST | None = Field(default=None, max_length=30)
    liked_foods: _NAME_LIST | None = Field(default=None, max_length=100)
    disliked_foods: _NAME_LIST | None = Field(default=None, max_length=100)
    timezone: str | None = None
    city: str | None = Field(default=None, max_length=120)
    budget_per_day_inr: float | None = Field(default=None, ge=0, le=100000)
    can_cook: bool | None = None
    cooking_time_minutes: int | None = Field(default=None, ge=0, le=600)
    wake_time: time | None = None
    sleep_time: time | None = None
    work_schedule: WorkSchedule | None = None
    onboarding_step: str | None = Field(default=None, max_length=64)

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v: str | None) -> str | None:
        return validate_timezone(v)

    @field_validator("cuisines", "liked_foods", "disliked_foods")
    @classmethod
    def _names(cls, v: list[str] | None) -> list[str] | None:
        return _clean_names(v)

    @field_validator("birth_date")
    @classmethod
    def _birth_date(cls, v: date | None) -> date | None:
        if v is None:
            return v
        today = date.today()
        if v >= today:
            raise ValueError("birth_date must be in the past")
        if today.year - v.year > 120:
            raise ValueError("birth_date is implausible")
        return v


class MealWindow(Schema):
    meal_period: MealPeriod
    start_time: time
    end_time: time
    enabled: bool = True

    @field_validator("start_time", "end_time", mode="before")
    @classmethod
    def _parse_hhmm(cls, v: object) -> object:
        if isinstance(v, str):
            parts = v.split(":")
            if len(parts) != 2 or not all(p.isdigit() for p in parts):
                raise ValueError("time must be HH:MM")
            hh, mm = int(parts[0]), int(parts[1])
            if not (0 <= hh <= 23 and 0 <= mm <= 59):
                raise ValueError("time must be HH:MM")
            return time(hh, mm)
        return v

    @field_serializer("start_time", "end_time")
    def _ser(self, value: time) -> str:
        return value.strftime("%H:%M")


class HealthProfileIn(Schema):
    consent: bool = False
    conditions: str | None = Field(default=None, max_length=2000)
    medications: str | None = Field(default=None, max_length=2000)
    clinician_instructions: str | None = Field(default=None, max_length=4000)
    is_pregnant: bool = False
    is_breastfeeding: bool = False
    eating_disorder_history: bool = False

    def has_sensitive_data(self) -> bool:
        return bool(
            (self.conditions or "").strip()
            or (self.medications or "").strip()
            or (self.clinician_instructions or "").strip()
            or self.is_pregnant
            or self.is_breastfeeding
            or self.eating_disorder_history
        )


class HealthProfileOut(ResponseSchema):
    consent_given: bool
    consent_version: str | None
    consent_given_at: datetime | None
    conditions: str | None
    medications: str | None
    clinician_instructions: str | None
    is_pregnant: bool
    is_breastfeeding: bool
    eating_disorder_history: bool
    requires_supervision: bool
    updated_at: datetime | None


class AllergyItem(Schema):
    allergen_code: AllergenCode
    severity: Severity = "allergy"
    notes: str | None = Field(default=None, max_length=500)

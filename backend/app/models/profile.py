from __future__ import annotations

import uuid
from datetime import date, datetime, time
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, Float, ForeignKey, Integer, String, Text, Time, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Timestamps, UUIDPk
from app.db.types import JSONType, UTCDateTime, utcnow

if TYPE_CHECKING:
    from app.models.user import User

ACTIVITY_LEVELS = ("sedentary", "light", "moderate", "active", "very_active")
GOALS = ("maintain", "healthy_eating", "lose_weight", "gain_muscle")
DIET_TYPES = ("veg", "vegan", "egg", "non_veg", "jain")
SEXES = ("male", "female")
WORK_SCHEDULES = ("day", "night", "rotating", "flexible")
MEAL_PERIODS = ("breakfast", "mid_morning", "lunch", "evening_snack", "dinner", "late_night")
ALLERGEN_CODES = (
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
)
ALLERGY_SEVERITIES = ("allergy", "intolerance", "preference")
CONSENT_TYPES = ("health_data", "ai_processing", "provider_sharing")


class Profile(Timestamps, Base):
    __tablename__ = "profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    birth_date: Mapped[date | None] = mapped_column(Date)
    sex_for_calculation: Mapped[str | None] = mapped_column(String(16))
    height_cm: Mapped[float | None] = mapped_column(Float)
    weight_kg: Mapped[float | None] = mapped_column(Float)
    target_weight_kg: Mapped[float | None] = mapped_column(Float)
    activity_level: Mapped[str | None] = mapped_column(String(32))
    exercise_days_per_week: Mapped[int | None] = mapped_column(Integer)
    goal: Mapped[str | None] = mapped_column(String(32))
    diet_type: Mapped[str | None] = mapped_column(String(16))
    cuisines: Mapped[list[str]] = mapped_column(JSONType, default=list)
    liked_foods: Mapped[list[str]] = mapped_column(JSONType, default=list)
    disliked_foods: Mapped[list[str]] = mapped_column(JSONType, default=list)
    timezone: Mapped[str | None] = mapped_column(String(64))
    city: Mapped[str | None] = mapped_column(String(120))
    budget_per_day_inr: Mapped[float | None] = mapped_column(Float)
    can_cook: Mapped[bool | None] = mapped_column(Boolean)
    cooking_time_minutes: Mapped[int | None] = mapped_column(Integer)
    wake_time: Mapped[time | None] = mapped_column(Time)
    sleep_time: Mapped[time | None] = mapped_column(Time)
    work_schedule: Mapped[str | None] = mapped_column(String(16))
    onboarding_step: Mapped[str | None] = mapped_column(String(64))
    onboarding_completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    user: Mapped[User] = relationship(back_populates="profile")


class MealSchedule(UUIDPk, Base):
    __tablename__ = "meal_schedules"
    __table_args__ = (UniqueConstraint("user_id", "meal_period"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    meal_period: Mapped[str] = mapped_column(String(32))
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class HealthProfile(Base):
    __tablename__ = "health_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    consent_given_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    consent_version: Mapped[str | None] = mapped_column(String(32))
    conditions_enc: Mapped[str | None] = mapped_column(Text)
    medications_enc: Mapped[str | None] = mapped_column(Text)
    clinician_instructions_enc: Mapped[str | None] = mapped_column(Text)
    is_pregnant: Mapped[bool] = mapped_column(Boolean, default=False)
    is_breastfeeding: Mapped[bool] = mapped_column(Boolean, default=False)
    eating_disorder_history: Mapped[bool] = mapped_column(Boolean, default=False)
    requires_supervision: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class UserAllergy(UUIDPk, Base):
    __tablename__ = "user_allergies"
    __table_args__ = (UniqueConstraint("user_id", "allergen_code"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    allergen_code: Mapped[str] = mapped_column(String(32))
    severity: Mapped[str] = mapped_column(String(16), default="allergy")
    notes: Mapped[str | None] = mapped_column(String(500))


class Consent(UUIDPk, Base):
    __tablename__ = "consents"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    consent_type: Mapped[str] = mapped_column(String(32))
    version: Mapped[str] = mapped_column(String(32))
    granted_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


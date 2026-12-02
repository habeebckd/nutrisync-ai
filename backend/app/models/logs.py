from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Date, Float, ForeignKey, Index, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAt, Timestamps, UUIDPk
from app.db.types import JSONType, UTCDateTime, utcnow

LOG_SOURCES = ("manual", "ai_text", "photo", "receipt", "voice", "barcode", "order", "recipe")
LOG_STATUSES = ("draft", "confirmed")


class FoodLog(UUIDPk, Timestamps, Base):
    __tablename__ = "food_logs"
    __table_args__ = (Index("ix_food_logs_user_id_local_date", "user_id", "local_date"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    food_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("foods.id", ondelete="SET NULL"))
    custom_name: Mapped[str | None] = mapped_column(String(200))
    meal_period: Mapped[str] = mapped_column(String(32))
    consumed_at: Mapped[datetime] = mapped_column(UTCDateTime)
    local_date: Mapped[date] = mapped_column(Date)
    quantity: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(16))
    grams: Mapped[float | None] = mapped_column(Float)
    consumed_fraction: Mapped[float] = mapped_column(Float, default=1.0)
    source: Mapped[str] = mapped_column(String(16), default="manual")
    status: Mapped[str] = mapped_column(String(16), default="confirmed")
    kcal: Mapped[float | None] = mapped_column(Float)
    protein_g: Mapped[float | None] = mapped_column(Float)
    carbs_g: Mapped[float | None] = mapped_column(Float)
    fat_g: Mapped[float | None] = mapped_column(Float)
    fibre_g: Mapped[float | None] = mapped_column(Float)
    confidence: Mapped[str] = mapped_column(String(16), default="unknown")
    nutrition_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)


class FavouriteMeal(UUIDPk, CreatedAt, Base):
    __tablename__ = "favourite_meals"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list)


class WaterLog(UUIDPk, Base):
    __tablename__ = "water_logs"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    amount_ml: Mapped[int] = mapped_column(Integer)
    logged_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    local_date: Mapped[date] = mapped_column(Date, index=True)


class BodyMetric(UUIDPk, Base):
    __tablename__ = "body_metrics"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    weight_kg: Mapped[float | None] = mapped_column(Float)
    steps: Mapped[int | None] = mapped_column(Integer)
    active_minutes: Mapped[int | None] = mapped_column(Integer)

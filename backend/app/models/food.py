from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, Float, ForeignKey, Index, String, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Timestamps, UUIDPk
from app.db.types import UTCDateTime

CONFIDENCE_LEVELS = ("verified", "calculated", "estimated", "unknown")
FOOD_STATES = ("raw", "cooked", "packaged", "prepared")
SERVING_UNITS = ("piece", "katori", "cup", "tbsp", "tsp", "plate", "bowl", "glass", "slice", "g", "ml")
ALLERGEN_PRESENCE = ("contains", "may_contain")


class Food(UUIDPk, Timestamps, Base):
    __tablename__ = "foods"

    name: Mapped[str] = mapped_column(String(200), index=True)
    slug: Mapped[str] = mapped_column(String(200), unique=True)
    category: Mapped[str] = mapped_column(String(50), index=True)
    cuisine: Mapped[str | None] = mapped_column(String(50))
    diet_type: Mapped[str] = mapped_column(String(16))
    state: Mapped[str] = mapped_column(String(16))
    kcal_100g: Mapped[float | None] = mapped_column(Float)
    protein_100g: Mapped[float | None] = mapped_column(Float)
    carbs_100g: Mapped[float | None] = mapped_column(Float)
    fat_100g: Mapped[float | None] = mapped_column(Float)
    fibre_100g: Mapped[float | None] = mapped_column(Float)
    sodium_mg_100g: Mapped[float | None] = mapped_column(Float)
    sugar_100g: Mapped[float | None] = mapped_column(Float)
    data_source: Mapped[str] = mapped_column(String(64))
    source_ref: Mapped[str | None] = mapped_column(String(500))
    confidence: Mapped[str] = mapped_column(String(16), default="unknown")
    allergen_status: Mapped[str] = mapped_column(String(16), default="unknown")
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    aliases: Mapped[list[FoodAlias]] = relationship(
        back_populates="food", cascade="all, delete-orphan", passive_deletes=True, lazy="selectin"
    )
    servings: Mapped[list[FoodServing]] = relationship(
        back_populates="food", cascade="all, delete-orphan", passive_deletes=True, lazy="selectin"
    )
    ingredients: Mapped[list[FoodIngredient]] = relationship(
        back_populates="food",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
        foreign_keys="FoodIngredient.food_id",
    )
    allergens: Mapped[list[FoodAllergen]] = relationship(
        back_populates="food", cascade="all, delete-orphan", passive_deletes=True, lazy="selectin"
    )


class FoodAlias(UUIDPk, Base):
    __tablename__ = "food_aliases"
    __table_args__ = (Index("ix_food_aliases_alias_lower", func.lower("alias")),)

    food_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("foods.id", ondelete="CASCADE"), index=True)
    alias: Mapped[str] = mapped_column(String(200))
    language: Mapped[str | None] = mapped_column(String(16))
    region: Mapped[str | None] = mapped_column(String(64))

    food: Mapped[Food] = relationship(back_populates="aliases")


class FoodServing(UUIDPk, Base):
    __tablename__ = "food_servings"

    food_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("foods.id", ondelete="CASCADE"), index=True)
    unit: Mapped[str] = mapped_column(String(16))
    label: Mapped[str] = mapped_column(String(100))
    grams: Mapped[float] = mapped_column(Float)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)

    food: Mapped[Food] = relationship(back_populates="servings")


class FoodIngredient(UUIDPk, Base):
    __tablename__ = "food_ingredients"

    food_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("foods.id", ondelete="CASCADE"), index=True)
    ingredient_name: Mapped[str] = mapped_column(String(200))
    ingredient_food_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("foods.id", ondelete="SET NULL"), nullable=True
    )
    grams: Mapped[float | None] = mapped_column(Float)

    food: Mapped[Food] = relationship(back_populates="ingredients", foreign_keys=[food_id])


class FoodAllergen(UUIDPk, Base):
    __tablename__ = "food_allergens"
    __table_args__ = (UniqueConstraint("food_id", "allergen_code"),)

    food_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("foods.id", ondelete="CASCADE"), index=True)
    allergen_code: Mapped[str] = mapped_column(String(32))
    presence: Mapped[str] = mapped_column(String(16), default="contains")

    food: Mapped[Food] = relationship(back_populates="allergens")


class AllergenSynonym(UUIDPk, Base):
    __tablename__ = "allergen_synonyms"
    __table_args__ = (UniqueConstraint("allergen_code", "term"),)

    allergen_code: Mapped[str] = mapped_column(String(32), index=True)
    term: Mapped[str] = mapped_column(String(100))

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

from sqlalchemy import Boolean, Date, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAt, Timestamps, UUIDPk
from app.db.types import JSONType


class Recipe(UUIDPk, Timestamps, Base):
    __tablename__ = "recipes"

    title: Mapped[str] = mapped_column(String(200), index=True)
    slug: Mapped[str] = mapped_column(String(200), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    cuisine: Mapped[str | None] = mapped_column(String(50))
    diet_type: Mapped[str] = mapped_column(String(16))
    servings: Mapped[int] = mapped_column(Integer, default=2)
    prep_minutes: Mapped[int] = mapped_column(Integer, default=0)
    cook_minutes: Mapped[int] = mapped_column(Integer, default=0)
    meal_periods: Mapped[list[str]] = mapped_column(JSONType, default=list)
    equipment: Mapped[list[str]] = mapped_column(JSONType, default=list)
    steps: Mapped[list[str]] = mapped_column(JSONType, default=list)
    is_public: Mapped[bool] = mapped_column(Boolean, default=True)
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )

    ingredients: Mapped[list[RecipeIngredient]] = relationship(
        back_populates="recipe", cascade="all, delete-orphan", passive_deletes=True, lazy="selectin"
    )


class RecipeIngredient(UUIDPk, Base):
    __tablename__ = "recipe_ingredients"

    recipe_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("recipes.id", ondelete="CASCADE"), index=True)
    food_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("foods.id", ondelete="RESTRICT"), index=True)
    grams: Mapped[float] = mapped_column(Float)
    note: Mapped[str | None] = mapped_column(String(200))

    recipe: Mapped[Recipe] = relationship(back_populates="ingredients")


class PantryItem(UUIDPk, Timestamps, Base):
    __tablename__ = "pantry_items"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    food_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("foods.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(16))
    expires_on: Mapped[dt.date | None] = mapped_column(Date)


class GroceryList(UUIDPk, CreatedAt, Base):
    __tablename__ = "grocery_lists"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))

    items: Mapped[list[GroceryItem]] = relationship(
        back_populates="grocery_list",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
        order_by="GroceryItem.name",
    )


class GroceryItem(UUIDPk, Base):
    __tablename__ = "grocery_items"

    list_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("grocery_lists.id", ondelete="CASCADE"), index=True)
    food_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("foods.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(16))
    checked: Mapped[bool] = mapped_column(Boolean, default=False)

    grocery_list: Mapped[GroceryList] = relationship(back_populates="items")


class MealPlan(UUIDPk, CreatedAt, Base):
    __tablename__ = "meal_plans"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    week_start: Mapped[dt.date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(16), default="draft")
    notes: Mapped[list[str]] = mapped_column(JSONType, default=list)

    items: Mapped[list[MealPlanItem]] = relationship(
        back_populates="plan",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
        order_by="MealPlanItem.date",
    )


class MealPlanItem(UUIDPk, Base):
    __tablename__ = "meal_plan_items"

    plan_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("meal_plans.id", ondelete="CASCADE"), index=True)
    date: Mapped[dt.date] = mapped_column(Date)
    meal_period: Mapped[str] = mapped_column(String(32))
    recipe_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("recipes.id", ondelete="SET NULL"))
    food_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("foods.id", ondelete="SET NULL"))
    servings: Mapped[float] = mapped_column(Float, default=1.0)
    details: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)

    plan: Mapped[MealPlan] = relationship(back_populates="items")

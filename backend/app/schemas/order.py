from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from app.schemas.common import Confidence, MealPeriod, Nutrients, ResponseSchema, Schema

IDEMPOTENCY_KEY = re.compile(r"^[A-Za-z0-9_-]{8,128}$")


class ProviderOut(ResponseSchema):
    provider: str
    display_name: str
    enabled: bool
    is_mock: bool
    capabilities: dict[str, bool]
    connected: bool


class ProviderMenuItem(ResponseSchema):
    external_item_id: str
    name: str
    restaurant: str
    price_inr: float | None
    price_label: str
    availability: Literal["available", "unknown", "unavailable"]
    is_mock: bool
    food_id: uuid.UUID | None
    serving: dict[str, float | str | None]
    nutrients: Nutrients
    confidence: Confidence
    data_source: str
    warnings: list[str]


class ProviderSearchOut(ResponseSchema):
    provider: str
    is_mock: bool
    meal_period: MealPeriod | None
    items: list[ProviderMenuItem]
    excluded_count: int


def reject_duplicates(ids: list[str]) -> None:
    if len(set(ids)) != len(ids):
        raise ValueError("each external_item_id may appear only once")


class OrderItemIn(Schema):
    external_item_id: str = Field(min_length=1, max_length=128)
    quantity: int = Field(ge=1, le=20)


class OrderDraftIn(Schema):
    provider: str = Field(min_length=1, max_length=32)
    items: list[OrderItemIn] = Field(min_length=1, max_length=20)
    delivery_address_label: str = Field(min_length=1, max_length=100)

    @field_validator("items")
    @classmethod
    def _unique(cls, value: list[OrderItemIn]) -> list[OrderItemIn]:
        reject_duplicates([i.external_item_id for i in value])
        return value


class OrderConfirmIn(Schema):
    confirm_items: Literal[True]
    confirm_address: Literal[True]
    confirm_total_inr: float = Field(ge=0)
    confirm_payment_method: str = Field(min_length=1, max_length=32)


class ConsumptionItemIn(Schema):
    external_item_id: str = Field(min_length=1, max_length=128)
    consumed_fraction: float = Field(ge=0, le=1)


class LogConsumptionIn(Schema):
    items: list[ConsumptionItemIn] = Field(min_length=1, max_length=20)

    @field_validator("items")
    @classmethod
    def _unique(cls, value: list[ConsumptionItemIn]) -> list[ConsumptionItemIn]:
        reject_duplicates([i.external_item_id for i in value])
        return value


class OrderItemOut(ResponseSchema):
    external_item_id: str
    name: str
    restaurant: str | None = None
    quantity: int
    unit_price_inr: float | None
    price_inr: float | None = None  # same as unit_price_inr
    line_total_inr: float
    food_id: uuid.UUID | None
    warnings: list[str] = Field(default_factory=list)


class OrderOut(ResponseSchema):
    id: uuid.UUID
    provider: str
    external_order_id: str | None
    status: Literal["draft", "awaiting_confirmation", "placed", "failed", "delivered"]
    items: list[OrderItemOut]
    delivery_address_label: str | None
    total_inr: float
    price_label: str | None
    payment_method: str | None
    payment_methods_available: list[str]
    is_mock: bool
    confirmed_at: datetime | None
    consumption_logged: bool
    created_at: datetime

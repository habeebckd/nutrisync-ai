from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, ForeignKey, Numeric, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamps, UUIDPk
from app.db.types import JSONType, UTCDateTime

ORDER_STATUSES = ("draft", "awaiting_confirmation", "placed", "failed", "delivered")


class ProviderConnection(UUIDPk, Timestamps, Base):
    __tablename__ = "provider_connections"
    __table_args__ = (UniqueConstraint("user_id", "provider"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="disconnected")
    scopes: Mapped[list[str]] = mapped_column(JSONType, default=list)
    token_enc: Mapped[str | None] = mapped_column(Text)
    external_user_hash: Mapped[str | None] = mapped_column(String(64))
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class Order(UUIDPk, Timestamps, Base):
    __tablename__ = "orders"
    __table_args__ = (UniqueConstraint("user_id", "idempotency_key"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(32))
    external_order_id: Mapped[str | None] = mapped_column(String(128))
    idempotency_key: Mapped[str | None] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32), default="draft")
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list)
    delivery_address_label: Mapped[str | None] = mapped_column(String(100))
    total_inr: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))
    payment_method: Mapped[str | None] = mapped_column(String(32))
    is_mock: Mapped[bool] = mapped_column(Boolean, default=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    consumption_logged_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

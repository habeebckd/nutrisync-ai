"""Order draft / confirm / consumption logging.

Orders need explicit confirmation plus an idempotency key. A delivered order
never creates food logs by itself: consumption is logged only on request.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound, SafetyBlocked, ValidationFailed
from app.models.food import Food
from app.models.order import Order
from app.models.user import User
from app.providers.base import Quote, require
from app.providers.registry import get_food_provider, get_quote, item_safety, matched_food, usable_provider
from app.schemas.food import FoodLogCreate
from app.schemas.order import IDEMPOTENCY_KEY, LogConsumptionIn, OrderConfirmIn, OrderDraftIn, OrderItemOut, OrderOut
from app.services.audit import record_audit
from app.services.ledger import logs as log_service
from app.services.safety.engine import build_context, evaluate


def get_order(db: Session, user_id: uuid.UUID, order_id: uuid.UUID) -> Order:
    order = db.get(Order, order_id)
    if order is None or order.user_id != user_id:
        raise NotFound("Order not found")
    return order


def to_out(order: Order) -> OrderOut:
    provider = get_food_provider(order.provider)
    return OrderOut(
        id=order.id,
        provider=order.provider,
        external_order_id=order.external_order_id,
        status=order.status,  # type: ignore[arg-type]
        items=[OrderItemOut.model_validate(i) for i in order.items],
        delivery_address_label=order.delivery_address_label,
        total_inr=order.total_inr,
        price_label=provider.price_label or None,
        payment_method=order.payment_method,
        payment_methods_available=list(provider.payment_methods),
        is_mock=order.is_mock,
        confirmed_at=order.confirmed_at,
        consumption_logged=order.consumption_logged_at is not None,
        created_at=order.created_at,
    )


def create_draft(db: Session, user: User, data: OrderDraftIn) -> Order:
    provider = usable_provider(data.provider)
    quote = get_quote(provider, [(i.external_item_id, i.quantity) for i in data.items])
    items = _checked_items(db, user, quote)
    order = Order(
        user_id=user.id,
        provider=provider.provider,
        status="awaiting_confirmation",
        items=items,
        delivery_address_label=data.delivery_address_label,
        total_inr=quote.total_inr,
        is_mock=provider.is_mock,
    )
    db.add(order)
    db.commit()
    return order


def _checked_items(db: Session, user: User, quote: Quote) -> list[dict[str, Any]]:
    """Order lines with safety warnings; raises SAFETY_BLOCKED on any conflict."""
    ctx = build_context(db, user)
    blocked: list[dict[str, Any]] = []
    items: list[dict[str, Any]] = []
    for line in quote.lines:
        food = matched_food(db, line.item)
        result = evaluate(item_safety(food, line.item), ctx)
        if result.excluded:
            blocked.append({"external_item_id": line.item.external_item_id, "reasons": result.reasons})
        items.append(
            {
                "external_item_id": line.item.external_item_id,
                "name": line.item.name,
                "restaurant": line.item.restaurant,
                "quantity": line.quantity,
                "unit_price_inr": line.item.price_inr,
                "price_inr": line.item.price_inr,
                "line_total_inr": line.line_total,
                "food_id": str(food.id) if food else None,
                "portion_grams": line.item.portion_grams,
                "warnings": result.warnings,
            }
        )
    if blocked:
        raise SafetyBlocked("Some items conflict with your allergies or diet", {"items": blocked})
    return items


def confirm(db: Session, user: User, order_id: uuid.UUID, key: str | None, data: OrderConfirmIn, ip: str | None) -> Order:
    if not key or not IDEMPOTENCY_KEY.match(key):
        raise ValidationFailed(
            "Idempotency-Key header is required (8-128 characters: letters, digits, '-' or '_')",
            {"header": "Idempotency-Key"},
        )
    existing = db.scalar(select(Order).where(Order.user_id == user.id, Order.idempotency_key == key))
    if existing is not None:
        if existing.id != order_id:
            raise Conflict("This Idempotency-Key was already used for another order")
        return existing  # replay: same result, no second placement
    order = get_order(db, user.id, order_id)
    if order.status != "awaiting_confirmation":
        raise Conflict("Order is not awaiting confirmation", {"status": order.status})
    if abs(round(data.confirm_total_inr, 2) - round(order.total_inr, 2)) > 0.009:
        raise Conflict("Confirmed total does not match the order total", {"total_inr": order.total_inr})
    provider = usable_provider(order.provider)
    require(provider, "order_placement")
    if data.confirm_payment_method not in provider.payment_methods:
        raise ValidationFailed("Unsupported payment method", {"supported": list(provider.payment_methods)})
    quote = get_quote(provider, [(i["external_item_id"], i["quantity"]) for i in order.items])
    if abs(quote.total_inr - order.total_inr) > 0.009:
        raise Conflict("Prices changed since the draft; review the updated order", {"total_inr": quote.total_inr})

    _checked_items(db, user, quote)  # allergies or diet may have changed since the draft

    try:
        # Atomic claim before placing: only one request can move the order on.
        claimed = db.execute(
            update(Order)
            .where(Order.id == order.id, Order.status == "awaiting_confirmation", Order.idempotency_key.is_(None))
            .values(idempotency_key=key)
        ).rowcount  # type: ignore[attr-defined]
    except IntegrityError:
        db.rollback()
        replay = db.scalar(select(Order).where(Order.user_id == user.id, Order.idempotency_key == key))
        if replay is not None and replay.id == order_id:
            return replay
        raise Conflict("This Idempotency-Key was already used") from None
    if not claimed:
        db.rollback()
        raise Conflict("Order is already being confirmed")
    placed = provider.place_order(
        quote, idempotency_key=key, address_label=order.delivery_address_label or "", payment_method=data.confirm_payment_method
    )
    order.external_order_id = placed.external_order_id
    order.status = placed.status
    order.payment_method = data.confirm_payment_method
    order.confirmed_at = datetime.now(UTC)
    record_audit(db, "order.confirmed", actor_user_id=user.id, entity="order", entity_id=order.id,
                 meta={"provider": order.provider, "is_mock": order.is_mock, "total_inr": order.total_inr}, ip=ip)
    db.commit()
    return order


def refresh_status(db: Session, order: Order) -> Order:
    """Sync status from the provider. Never logs food, even when delivered."""
    if order.status != "placed" or not order.external_order_id:
        return order
    provider = get_food_provider(order.provider)
    if not provider.enabled or not provider.capabilities.order_status:
        return order
    status = provider.order_status(order.external_order_id)
    if status in ("placed", "delivered", "failed") and status != order.status:
        order.status = status
        db.commit()
    return order


def list_orders(db: Session, user_id: uuid.UUID) -> list[Order]:
    return list(db.scalars(select(Order).where(Order.user_id == user_id).order_by(Order.created_at.desc())))


def log_consumption(db: Session, user: User, order: Order, data: LogConsumptionIn) -> list[Any]:
    if order.status not in ("placed", "delivered"):
        raise Conflict("Only placed or delivered orders can be logged", {"status": order.status})
    if order.consumption_logged_at is not None:
        raise Conflict("Consumption for this order was already logged")
    by_id = {i["external_item_id"]: i for i in order.items}
    unknown = [c.external_item_id for c in data.items if c.external_item_id not in by_id]
    if unknown:
        raise ValidationFailed("Items are not part of this order", {"external_item_ids": unknown})
    claimed = db.execute(
        update(Order)
        .where(Order.id == order.id, Order.consumption_logged_at.is_(None))
        .values(consumption_logged_at=datetime.now(UTC))
    ).rowcount  # type: ignore[attr-defined]
    if not claimed:
        raise Conflict("Consumption for this order was already logged")
    logs = []
    for consumed in data.items:
        if consumed.consumed_fraction == 0:
            continue
        item = by_id[consumed.external_item_id]
        food = db.get(Food, uuid.UUID(item["food_id"])) if item.get("food_id") else None
        grams = (item.get("portion_grams") or 0) * item["quantity"]
        if food is not None and food.is_active and grams > 0:
            payload = FoodLogCreate(food_id=food.id, quantity=grams, unit="g",
                                    consumed_fraction=consumed.consumed_fraction)
        else:
            payload = FoodLogCreate.model_validate(
                {"custom_name": item["name"], "custom_nutrients": {}, "quantity": item["quantity"],
                 "unit": "plate", "consumed_fraction": consumed.consumed_fraction}
            )
        log = log_service.create_log(db, user, payload, source="order")
        # A restaurant dish is only matched to a catalogue dish, so it is never better than estimated.
        if log.confidence != "unknown":
            log.confidence = "estimated"
        log.nutrition_snapshot = {
            **log.nutrition_snapshot,
            "confidence": log.confidence,
            "order": {"order_id": str(order.id), "provider": order.provider, "is_mock": order.is_mock},
        }
        logs.append(log)
    db.commit()
    return logs

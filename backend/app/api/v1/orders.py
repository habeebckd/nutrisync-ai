from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Header, Request, status

from app.api.deps import CurrentUser, DbSession, client_ip
from app.schemas.food import FoodLogOut
from app.schemas.order import LogConsumptionIn, OrderConfirmIn, OrderDraftIn, OrderOut
from app.services import orders as order_service
from app.services.ledger import logs as log_service

router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("/draft", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_draft(body: OrderDraftIn, user: CurrentUser, db: DbSession) -> OrderOut:
    return order_service.to_out(order_service.create_draft(db, user, body))


@router.get("", response_model=list[OrderOut])
def list_orders(user: CurrentUser, db: DbSession) -> list[OrderOut]:
    return [order_service.to_out(o) for o in order_service.list_orders(db, user.id)]


@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: uuid.UUID, user: CurrentUser, db: DbSession) -> OrderOut:
    order = order_service.get_order(db, user.id, order_id)
    return order_service.to_out(order_service.refresh_status(db, order))


@router.post("/{order_id}/confirm", response_model=OrderOut)
def confirm(
    order_id: uuid.UUID,
    body: OrderConfirmIn,
    request: Request,
    user: CurrentUser,
    db: DbSession,
    idempotency_key: Annotated[str | None, Header()] = None,
) -> OrderOut:
    return order_service.to_out(
        order_service.confirm(db, user, order_id, idempotency_key, body, client_ip(request))
    )


@router.post("/{order_id}/log-consumption", response_model=list[FoodLogOut], status_code=status.HTTP_201_CREATED)
def log_consumption(order_id: uuid.UUID, body: LogConsumptionIn, user: CurrentUser, db: DbSession) -> list[FoodLogOut]:
    order = order_service.get_order(db, user.id, order_id)
    return [log_service.to_out(log) for log in order_service.log_consumption(db, user, order, body)]

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.ai.providers import LLMProvider, get_provider
from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.rate_limit import rate_limit
from app.schemas.food import (
    DailyLedger,
    FoodLogCreate,
    FoodLogOut,
    FoodLogPatch,
    ImageStatus,
    ParseImageIn,
    ParseTextIn,
    ParseTextOut,
    RepeatIn,
)
from app.services.ledger import logs as log_service
from app.services.ledger.daily import build_ledger
from app.services.ledger.image import parse_image
from app.services.ledger.parse import parse_text
from app.services.profile import ensure_profile, local_today

Ack = Annotated[bool, Query(description="Log even though it conflicts with a listed allergy")]

router = APIRouter(prefix="/logs", tags=["logs"])
ledger_router = APIRouter(prefix="/ledger", tags=["ledger"])


@router.get("", response_model=list[FoodLogOut])
def list_logs(user: CurrentUser, db: DbSession, date: date | None = None) -> list[FoodLogOut]:
    local_date = date or local_today(ensure_profile(db, user))
    return [log_service.to_out(log) for log in log_service.logs_for_date(db, user.id, local_date)]


@router.post("", response_model=FoodLogOut, status_code=status.HTTP_201_CREATED)
def create_log(
    body: FoodLogCreate, user: CurrentUser, db: DbSession, acknowledge_allergens: Ack = False
) -> FoodLogOut:
    if body.status == "confirmed":
        item = log_service.safety_item_for(db, body.food_id, body.custom_name)
        log_service.require_allergy_ack(db, user, [item], acknowledge_allergens)
    log = log_service.create_log(db, user, body)
    db.commit()
    return log_service.to_out_logged(db, log)


@router.post("/repeat", response_model=list[FoodLogOut], status_code=status.HTTP_201_CREATED)
def repeat(
    body: RepeatIn, user: CurrentUser, db: DbSession, acknowledge_allergens: Ack = False
) -> list[FoodLogOut]:
    sources = log_service.repeat_sources(db, user, body.source_date, body.meal_period)
    log_service.require_allergy_ack(db, user, log_service.log_safety_items(db, sources), acknowledge_allergens)
    logs = log_service.repeat_logs(db, user, body.source_date, body.meal_period)
    db.commit()
    return [log_service.to_out_logged(db, log) for log in logs]


@router.post("/parse-text", response_model=ParseTextOut)
def parse(body: ParseTextIn, user: CurrentUser, db: DbSession) -> ParseTextOut:
    """Drafts are never saved here; the client confirms them via POST /logs."""
    return parse_text(db, user, body.text)


@router.get("/parse-image", response_model=ImageStatus)
def image_status(_user: CurrentUser) -> ImageStatus:
    return ImageStatus(available=get_settings().llm_provider != "mock")


@router.post("/parse-image", response_model=ParseTextOut, dependencies=[Depends(rate_limit("assistant"))])
def read_image(
    body: ParseImageIn, user: CurrentUser, db: DbSession, provider: Annotated[LLMProvider, Depends(get_provider)]
) -> ParseTextOut:
    """Drafts only. The image is sent to the AI service with consent and never stored."""
    return parse_image(db, user, provider, body)


@router.patch("/{log_id}", response_model=FoodLogOut)
def patch_log(
    log_id: uuid.UUID, body: FoodLogPatch, user: CurrentUser, db: DbSession, acknowledge_allergens: Ack = False
) -> FoodLogOut:
    log = log_service.get_log(db, user.id, log_id)
    if body.status == "confirmed" and log.status == "draft":
        log_service.require_allergy_ack(db, user, log_service.log_safety_items(db, [log]), acknowledge_allergens)
    log = log_service.patch_log(db, log, body)
    db.commit()
    return log_service.to_out(log)


@router.delete("/{log_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_log(log_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    db.delete(log_service.get_log(db, user.id, log_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{log_id}/confirm", response_model=FoodLogOut)
def confirm(
    log_id: uuid.UUID, user: CurrentUser, db: DbSession, acknowledge_allergens: Ack = False
) -> FoodLogOut:
    log = log_service.get_log(db, user.id, log_id)
    if log.status == "draft":
        log_service.require_allergy_ack(db, user, log_service.log_safety_items(db, [log]), acknowledge_allergens)
    log = log_service.confirm_log(db, log)
    db.commit()
    return log_service.to_out_logged(db, log)


@ledger_router.get("/today", response_model=DailyLedger)
def ledger_today(user: CurrentUser, db: DbSession) -> DailyLedger:
    return build_ledger(db, user)


@ledger_router.get("", response_model=DailyLedger)
def ledger_for(user: CurrentUser, db: DbSession, date: date | None = None) -> DailyLedger:
    return build_ledger(db, user, date)

"""Water and body-metric tracking."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Query, Response, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.errors import NotFound
from app.models.logs import BodyMetric, WaterLog
from app.schemas.food import BodyMetricIn, BodyMetricOut, WaterDay, WaterIn, WaterLogOut
from app.services.ledger.logs import localise
from app.services.nutrition.targets import current_target
from app.services.profile import ensure_profile, local_today

water_router = APIRouter(prefix="/water", tags=["water"])
metrics_router = APIRouter(prefix="/metrics", tags=["metrics"])


@water_router.get("", response_model=WaterDay)
def get_water(user: CurrentUser, db: DbSession, date: date | None = None) -> WaterDay:
    local_date = date or local_today(ensure_profile(db, user))
    rows = db.scalars(
        select(WaterLog)
        .where(WaterLog.user_id == user.id, WaterLog.local_date == local_date)
        .order_by(WaterLog.logged_at)
    ).all()
    target = current_target(db, user.id)
    return WaterDay(
        local_date=local_date,
        total_ml=sum(r.amount_ml for r in rows),
        target_ml=target.water_ml if target else None,
        items=[WaterLogOut.model_validate(r) for r in rows],
    )


@water_router.post("", response_model=WaterLogOut, status_code=status.HTTP_201_CREATED)
def add_water(body: WaterIn, user: CurrentUser, db: DbSession) -> WaterLogOut:
    profile = ensure_profile(db, user)
    logged_at = body.logged_at or datetime.now(UTC)
    local_date, _ = localise(profile, logged_at)
    row = WaterLog(user_id=user.id, amount_ml=body.amount_ml, logged_at=logged_at, local_date=local_date)
    db.add(row)
    db.commit()
    return WaterLogOut.model_validate(row)


@water_router.delete("/{water_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_water(water_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    row = db.get(WaterLog, water_id)
    if row is None or row.user_id != user.id:
        raise NotFound("Water log not found")
    db.delete(row)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@metrics_router.get("/body", response_model=list[BodyMetricOut])
def list_body_metrics(
    user: CurrentUser, db: DbSession, limit: Annotated[int, Query(ge=1, le=365)] = 30
) -> list[BodyMetricOut]:
    rows = db.scalars(
        select(BodyMetric)
        .where(BodyMetric.user_id == user.id)
        .order_by(BodyMetric.recorded_at.desc())
        .limit(limit)
    ).all()
    return [BodyMetricOut.model_validate(r) for r in rows]


@metrics_router.post("/body", response_model=BodyMetricOut, status_code=status.HTTP_201_CREATED)
def add_body_metric(body: BodyMetricIn, user: CurrentUser, db: DbSession) -> BodyMetricOut:
    row = BodyMetric(
        user_id=user.id,
        recorded_at=body.recorded_at or datetime.now(UTC),
        weight_kg=body.weight_kg,
        steps=body.steps,
        active_minutes=body.active_minutes,
    )
    db.add(row)
    db.commit()
    return BodyMetricOut.model_validate(row)

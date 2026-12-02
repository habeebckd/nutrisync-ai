"""Analytics, notification preferences and privacy."""

from __future__ import annotations

from datetime import date, time
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query, Request, Response, status
from pydantic import Field, field_serializer

from app.api.deps import CurrentUser, DbSession, client_ip
from app.models.admin import NotificationPreference
from app.schemas.common import ResponseSchema, Schema
from app.services import privacy
from app.services.analytics import AnalyticsSummary, summary

analytics_router = APIRouter(prefix="/analytics", tags=["analytics"])
notifications_router = APIRouter(prefix="/notifications", tags=["notifications"])
privacy_router = APIRouter(prefix="/privacy", tags=["privacy"])


@analytics_router.get("/summary", response_model=AnalyticsSummary)
def analytics_summary(
    user: CurrentUser,
    db: DbSession,
    range_: Annotated[Literal["week", "month"], Query(alias="range")] = "week",
    end: Annotated[date | None, Query(ge=date(2000, 1, 1), le=date(2100, 1, 1))] = None,
) -> AnalyticsSummary:
    return summary(db, user, range_, end)


class NotificationPrefs(Schema):
    meal_reminders: bool = True
    water_reminders: bool = True
    daily_summary: bool = False
    quiet_start: time | None = None
    quiet_end: time | None = None
    max_per_day: int = Field(default=4, ge=0, le=24)


class NotificationPrefsOut(NotificationPrefs, ResponseSchema):
    @field_serializer("quiet_start", "quiet_end")
    def _hhmm(self, value: time | None) -> str | None:
        return value.strftime("%H:%M") if value else None


@notifications_router.get("/preferences", response_model=NotificationPrefsOut)
def get_preferences(user: CurrentUser, db: DbSession) -> NotificationPrefsOut:
    row = db.get(NotificationPreference, user.id)
    return NotificationPrefsOut.model_validate(row) if row else NotificationPrefsOut()


@notifications_router.put("/preferences", response_model=NotificationPrefsOut)
def put_preferences(body: NotificationPrefs, user: CurrentUser, db: DbSession) -> NotificationPrefsOut:
    row = db.get(NotificationPreference, user.id)
    if row is None:
        row = NotificationPreference(user_id=user.id)
        db.add(row)
    for key, value in body.model_dump().items():
        setattr(row, key, value)
    db.commit()
    return NotificationPrefsOut.model_validate(row)


@privacy_router.get("/export")
def export(user: CurrentUser, db: DbSession, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = "no-store"
    return privacy.export_data(db, user)


class DeleteAccountIn(Schema):
    confirm: Literal["DELETE"]


@privacy_router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(body: DeleteAccountIn, request: Request, user: CurrentUser, db: DbSession) -> Response:
    privacy.delete_account(db, user, client_ip(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)

"""Weekly and monthly summaries. Days without logs are unknown (null), not zero."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.logs import FoodLog, WaterLog
from app.models.nutrition import NutritionTarget
from app.models.user import User
from app.schemas.common import Nutrients, ResponseSchema
from app.services.ledger.logs import localise
from app.services.nutrition.conversion import NUTRIENT_KEYS, sum_nutrients
from app.services.nutrition.targets import target_history
from app.services.profile import ensure_profile, local_today

RANGE_DAYS = {"week": 7, "month": 30}


class AnalyticsDay(ResponseSchema):
    local_date: date
    consumed: Nutrients
    target_kcal: float | None
    water_ml: int
    logs: int


class HomeVsOrdered(ResponseSchema):
    bought: int = 0  # shop or restaurant, entered by hand
    home: int
    ordered: int
    other: int


class TrendPoint(ResponseSchema):
    local_date: date
    value: float | None


class AnalyticsSummary(ResponseSchema):
    range: Literal["week", "month"]
    days: list[AnalyticsDay]
    averages: Nutrients
    food_diversity: int
    home_vs_ordered: HomeVsOrdered
    protein_trend: list[TrendPoint]
    fibre_trend: list[TrendPoint]


def _target_on(targets: list[tuple[date, NutritionTarget]], day: date) -> float | None:
    """Target in force that day: newest professional one, else newest version."""
    active = [t for effective, t in targets if effective <= day]
    if not active:
        return None
    return max(active, key=lambda t: (t.formula == "professional", t.version)).energy_kcal


def _food_key(log: FoodLog) -> str:
    return str(log.food_id) if log.food_id else (log.custom_name or "").strip().lower()


def summary(db: Session, user: User, range_: Literal["week", "month"], end: date | None) -> AnalyticsSummary:
    profile = ensure_profile(db, user)
    end = end or local_today(profile)
    start = end - timedelta(days=RANGE_DAYS[range_] - 1)
    logs = list(
        db.scalars(
            select(FoodLog).where(
                FoodLog.user_id == user.id,
                FoodLog.status == "confirmed",
                FoodLog.local_date >= start,
                FoodLog.local_date <= end,
            )
        )
    )
    water = {
        day: int(total)
        for day, total in db.execute(
            select(WaterLog.local_date, func.sum(WaterLog.amount_ml))
            .where(WaterLog.user_id == user.id, WaterLog.local_date >= start, WaterLog.local_date <= end)
            .group_by(WaterLog.local_date)
        )
    }
    targets = [(localise(profile, t.effective_from)[0], t) for t in target_history(db, user.id)]
    by_day: dict[date, list[FoodLog]] = {}
    for log in logs:
        by_day.setdefault(log.local_date, []).append(log)

    days: list[AnalyticsDay] = []
    for offset in range(RANGE_DAYS[range_]):
        day = start + timedelta(days=offset)
        day_logs = by_day.get(day, [])
        rows = [{k: getattr(log, k) for k in NUTRIENT_KEYS} for log in day_logs]
        totals, _ = sum_nutrients(rows)
        consumed = {k: totals[k] if any(r[k] is not None for r in rows) else None for k in NUTRIENT_KEYS}
        days.append(
            AnalyticsDay(
                local_date=day,
                consumed=Nutrients(**consumed),
                target_kcal=_target_on(targets, day),
                water_ml=water.get(day, 0),
                logs=len(day_logs),
            )
        )

    averages: dict[str, float | None] = {}
    for key in NUTRIENT_KEYS:
        known = [v for d in days if (v := getattr(d.consumed, key)) is not None]
        averages[key] = round(sum(known) / len(known), 1) if known else None
    ordered = sum(log.source == "order" for log in logs)
    places = [(log.nutrition_snapshot or {}).get("place") for log in logs]
    home = sum(log.source == "recipe" or (p == "home" and log.source != "order") for log, p in zip(logs, places, strict=True))
    bought = sum(p in ("shop", "restaurant") and log.source not in ("recipe", "order") for log, p in zip(logs, places, strict=True))
    return AnalyticsSummary(
        range=range_,
        days=days,
        averages=Nutrients(**averages),
        food_diversity=len({_food_key(log) for log in logs}),
        home_vs_ordered=HomeVsOrdered(home=home, ordered=ordered, bought=bought, other=len(logs) - home - ordered - bought),
        protein_trend=[TrendPoint(local_date=d.local_date, value=d.consumed.protein_g) for d in days],
        fibre_trend=[TrendPoint(local_date=d.local_date, value=d.consumed.fibre_g) for d in days],
    )

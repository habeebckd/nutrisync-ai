"""Daily ledger: totals, remaining, uncertainty and neutral guidance."""

from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.logs import FoodLog, WaterLog
from app.models.user import User
from app.schemas.common import Nutrients
from app.schemas.food import DailyLedger, Uncertainty
from app.schemas.targets import NutritionTargetOut
from app.services.ledger.logs import localise, logs_for_date, windows_for
from app.services.ledger.meal_periods import MAIN_MEALS, MEAL_ORDER, detect_meal_period, window_has_ended
from app.services.nutrition import health_alerts
from app.services.nutrition.conversion import NUTRIENT_KEYS, sum_nutrients
from app.services.nutrition.supervision import SUPERVISION_NOTICE
from app.services.nutrition.targets import current_target
from app.services.profile import ensure_profile, supervision_for

TARGET_FIELDS = {
    "kcal": "energy_kcal",
    "protein_g": "protein_g",
    "carbs_g": "carbs_g",
    "fat_g": "fat_g",
    "fibre_g": "fibre_g",
}
OVER_TARGET_GUIDANCE = (
    "You've reached today's estimated energy target. If you're still hungry, vegetables, dal or a glass of "
    "buttermilk are lighter options."
)


def water_total(db: Session, user_id: object, local_date: date) -> int:
    total = db.scalar(
        select(func.coalesce(func.sum(WaterLog.amount_ml), 0)).where(
            WaterLog.user_id == user_id, WaterLog.local_date == local_date
        )
    )
    return int(total or 0)


def estimated_share(logs: list[FoodLog]) -> float:
    if not logs:
        return 0.0
    uncertain = {"estimated", "unknown"}
    total_kcal = sum(log.kcal or 0.0 for log in logs)
    if total_kcal > 0:
        share = sum(log.kcal or 0.0 for log in logs if log.confidence in uncertain) / total_kcal
    else:
        share = sum(1 for log in logs if log.confidence in uncertain) / len(logs)
    return round(share, 2)


def build_ledger(db: Session, user: User, local_date: date | None = None, now: datetime | None = None) -> DailyLedger:
    profile = ensure_profile(db, user)
    now = now or datetime.now(UTC)
    today, local_now = localise(profile, now)
    local_date = local_date or today
    logs = logs_for_date(db, user.id, local_date, confirmed_only=True)
    totals, unknown_items = sum_nutrients([{k: getattr(log, k) for k in NUTRIENT_KEYS} for log in logs])
    target = current_target(db, user.id)

    remaining: dict[str, float | None] = dict.fromkeys(NUTRIENT_KEYS)
    percent: dict[str, float | None] = dict.fromkeys(NUTRIENT_KEYS)
    if target is not None:
        for key, attr in TARGET_FIELDS.items():
            goal = float(getattr(target, attr))
            remaining[key] = round(max(goal - totals[key], 0.0), 1)
            percent[key] = round(totals[key] / goal * 100, 1) if goal > 0 else None

    windows = windows_for(db, user.id)
    current_period: str | None = None
    remaining_periods: list[str] = []
    missed_periods: list[str] = []
    if local_date == today:
        current_period = detect_meal_period(local_now.time(), windows)
        logged = {log.meal_period for log in logs}
        order = {p: i for i, p in enumerate(MEAL_ORDER)}
        for w in sorted(windows, key=lambda w: order.get(w.meal_period, 99)):
            if not w.enabled:
                continue
            if w.meal_period == current_period or (
                w.meal_period not in logged and not window_has_ended(local_now.time(), w)
            ):
                remaining_periods.append(w.meal_period)
            if (
                w.meal_period in MAIN_MEALS
                and w.meal_period not in logged
                and window_has_ended(local_now.time(), w)
            ):
                missed_periods.append(w.meal_period)

    guidance: list[str] = []
    if supervision_for(db, user.id).requires_supervision or (target is not None and target.restricted):
        guidance.append(SUPERVISION_NOTICE)
    if target is not None and totals["kcal"] >= target.energy_kcal:
        guidance.append(OVER_TARGET_GUIDANCE)
    if unknown_items:
        guidance.append(f"{unknown_items} item(s) have unknown nutrition values and are not fully counted.")
    share = estimated_share(logs)
    if logs and share >= 0.5:
        guidance.append("Most of today's numbers are estimates; treat totals as approximate.")
    if target is None:
        guidance.append("Complete onboarding to get your daily targets.")

    return DailyLedger(
        local_date=local_date,
        timezone=profile.timezone or "",
        target=NutritionTargetOut.model_validate(target) if target is not None else None,
        consumed=Nutrients(**totals),
        remaining=Nutrients(**remaining),
        percent=Nutrients(**percent),
        water_ml=water_total(db, user.id, local_date),
        current_meal_period=current_period,
        remaining_meal_periods=remaining_periods,
        missed_meal_periods=missed_periods,
        uncertainty=Uncertainty(estimated_share=share, unknown_items=unknown_items),
        guidance=guidance,
        health_alerts=health_alerts.for_day(logs, target.energy_kcal if target else None)
        if health_alerts.allowed_for(db, user.id)
        else [],
        logs_count=len(logs),
    )

"""Food log CRUD with nutrient snapshots."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AllergyConfirmationRequired, NotFound, ValidationFailed
from app.models.food import Food
from app.models.logs import FoodLog
from app.models.profile import Profile
from app.models.user import User
from app.schemas.common import Nutrients
from app.schemas.food import FoodLogCreate, FoodLogOut, FoodLogPatch
from app.services.foods import get_food, per_100g, serving_options
from app.services.ledger.meal_periods import Window, detect_meal_period
from app.services.nutrition.conversion import (
    NUTRIENT_KEYS,
    ServingOption,
    UnknownUnit,
    scale_nutrients,
    scale_per_100g,
    to_grams,
)
from app.services.profile import ensure_profile, get_meal_schedule, user_zone
from app.services.nutrition import health_alerts
from app.services.safety.engine import SafetyItem, allergy_conflicts, build_context, item_from_food

CUSTOM_SOURCE = "user_entered"


def windows_for(db: Session, user_id: uuid.UUID) -> list[Window]:
    return [Window(w.meal_period, w.start_time, w.end_time, w.enabled) for w in get_meal_schedule(db, user_id)]


def localise(profile: Profile, consumed_at: datetime) -> tuple[date, datetime]:
    if consumed_at.tzinfo is None:
        consumed_at = consumed_at.replace(tzinfo=user_zone(profile))
    local = consumed_at.astimezone(user_zone(profile))
    return local.date(), local


def food_snapshot(food: Food) -> dict[str, Any]:
    return {
        "kind": "food",
        "food_name": food.name,
        "data_source": food.data_source,
        "confidence": food.confidence,
        "per_100g": per_100g(food),
        "health": {"sodium_mg": food.sodium_mg_100g, "sugar_g": food.sugar_100g, "category": food.category},
        "servings": [{"unit": o.unit, "label": o.label, "grams": o.grams} for o in serving_options(food)],
        "snapshot_at": datetime.now(UTC).isoformat(),
    }


def _confidence_for(nutrients: dict[str, float | None], base: str) -> str:
    if nutrients.get("kcal") is None:
        return "unknown"
    return base


def _apply_nutrients(log: FoodLog) -> None:
    snap = log.nutrition_snapshot or {}
    if snap.get("kind") == "food":
        options = [ServingOption(s["unit"], s["label"], s["grams"]) for s in snap.get("servings", [])]
        try:
            result = to_grams(log.quantity, log.unit, options)
        except UnknownUnit as exc:
            raise ValidationFailed(
                f"Unit '{exc.unit}' is not available for this food", {"available_units": exc.available}
            ) from None
        log.grams = result.grams
        nutrients = scale_per_100g(snap["per_100g"], result.grams, log.consumed_fraction)
        snap = {
            **snap,
            "serving": {"unit": result.serving.unit, "label": result.serving.label, "grams": result.serving.grams},
            "density_assumed": result.density_assumed,
        }
        log.confidence = _confidence_for(nutrients, snap.get("confidence", "unknown"))
    else:
        custom = snap.get("custom_nutrients", {})
        log.grams = log.quantity if log.unit in ("g", "ml") else None
        nutrients = scale_nutrients(custom, log.consumed_fraction)
        log.confidence = _confidence_for(nutrients, snap.get("confidence", "estimated"))
    log.nutrition_snapshot = snap
    for key in NUTRIENT_KEYS:
        setattr(log, key, nutrients[key])


def create_log(
    db: Session,
    user: User,
    data: FoodLogCreate,
    *,
    source: str | None = None,
    now: datetime | None = None,
    extra: dict[str, Any] | None = None,
) -> FoodLog:
    profile = ensure_profile(db, user)
    consumed_at = data.consumed_at or now or datetime.now(UTC)
    local_date, local_dt = localise(profile, consumed_at)
    meal_period = data.meal_period or detect_meal_period(local_dt.time(), windows_for(db, user.id))
    if data.food_id is not None:
        food = get_food(db, data.food_id)
        snapshot = food_snapshot(food)
    else:
        assert data.custom_nutrients is not None
        snapshot = {
            "kind": "custom",
            "food_name": data.custom_name,
            "data_source": CUSTOM_SOURCE,
            "confidence": "estimated",
            "custom_nutrients": data.custom_nutrients.model_dump(),
            **(extra or {}),
        }
    if data.place:
        snapshot["place"] = data.place
    log = FoodLog(
        user_id=user.id,
        food_id=data.food_id,
        custom_name=data.custom_name,
        meal_period=meal_period,
        consumed_at=consumed_at.astimezone(UTC),
        local_date=local_date,
        quantity=data.quantity,
        unit=data.unit,
        consumed_fraction=data.consumed_fraction,
        source=source or data.source,
        status=data.status,
        nutrition_snapshot=snapshot,
    )
    _apply_nutrients(log)
    db.add(log)
    db.flush()
    return log


def safety_item_for(db: Session, food_id: uuid.UUID | None, name: str | None) -> SafetyItem:
    food = db.get(Food, food_id) if food_id else None
    return item_from_food(food) if food else SafetyItem(name=name or "", diet_type=None)


def require_allergy_ack(db: Session, user: User, items: list[SafetyItem], acknowledged: bool) -> None:
    """Logging records what was eaten, so a conflict needs a clear confirmation, not a ban."""
    if acknowledged:
        return
    ctx = build_context(db, user)
    found = [f"{item.name}: {reason}" for item in items for reason in allergy_conflicts(item, ctx)]
    if found:
        raise AllergyConfirmationRequired(details={"reasons": list(dict.fromkeys(found))})


def log_safety_items(db: Session, logs: list[FoodLog]) -> list[SafetyItem]:
    return [safety_item_for(db, x.food_id, (x.nutrition_snapshot or {}).get("food_name") or x.custom_name) for x in logs]


def get_log(db: Session, user_id: uuid.UUID, log_id: uuid.UUID) -> FoodLog:
    log = db.get(FoodLog, log_id)
    if log is None or log.user_id != user_id:
        raise NotFound("Food log not found")
    return log


def _refresh_snapshot_from_catalogue(db: Session, log: FoodLog) -> None:
    if log.food_id is None:
        return
    food = db.get(Food, log.food_id)
    if food is not None and food.is_active:
        place = (log.nutrition_snapshot or {}).get("place")
        log.nutrition_snapshot = {**food_snapshot(food), **({"place": place} if place else {})}


def confirm_log(db: Session, log: FoodLog) -> FoodLog:
    if log.status != "confirmed":
        # Nutrients are snapshotted at confirmation time.
        _refresh_snapshot_from_catalogue(db, log)
        log.status = "confirmed"
        _apply_nutrients(log)
    db.flush()
    return log


def patch_log(db: Session, log: FoodLog, data: FoodLogPatch) -> FoodLog:
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    status = changes.pop("status", None)
    for key, value in changes.items():
        setattr(log, key, value)
    if status == "confirmed" and log.status == "draft":
        confirm_log(db, log)
    else:
        if status is not None:
            log.status = status
        _apply_nutrients(log)
    db.flush()
    return log


def logs_for_date(db: Session, user_id: uuid.UUID, local_date: date, *, confirmed_only: bool = False) -> list[FoodLog]:
    stmt = select(FoodLog).where(FoodLog.user_id == user_id, FoodLog.local_date == local_date)
    if confirmed_only:
        stmt = stmt.where(FoodLog.status == "confirmed")
    return list(db.scalars(stmt.order_by(FoodLog.consumed_at)))


def repeat_sources(db: Session, user: User, source_date: date, meal_period: str) -> list[FoodLog]:
    return [x for x in logs_for_date(db, user.id, source_date, confirmed_only=True) if x.meal_period == meal_period]


def repeat_logs(db: Session, user: User, source_date: date, meal_period: str, now: datetime | None = None) -> list[FoodLog]:
    profile = ensure_profile(db, user)
    now = now or datetime.now(UTC)
    today, _ = localise(profile, now)
    sources = repeat_sources(db, user, source_date, meal_period)
    copies: list[FoodLog] = []
    for src in sources:
        copy = FoodLog(
            user_id=user.id,
            food_id=src.food_id,
            custom_name=src.custom_name,
            meal_period=meal_period,
            consumed_at=now,
            local_date=today,
            quantity=src.quantity,
            unit=src.unit,
            consumed_fraction=src.consumed_fraction,
            source=src.source if src.source != "order" else "manual",
            status="confirmed",
            nutrition_snapshot=dict(src.nutrition_snapshot or {}),
        )
        _apply_nutrients(copy)
        db.add(copy)
        copies.append(copy)
    db.flush()
    return copies


def to_out(log: FoodLog) -> FoodLogOut:
    snap = log.nutrition_snapshot or {}
    serving = snap.get("serving") or {}
    return FoodLogOut(
        id=log.id,
        food_id=log.food_id,
        name=snap.get("food_name") or log.custom_name or "Unknown food",
        custom_name=log.custom_name,
        meal_period=log.meal_period,
        consumed_at=log.consumed_at,
        local_date=log.local_date,
        quantity=log.quantity,
        unit=log.unit,
        grams=log.grams,
        serving_label=serving.get("label"),
        consumed_fraction=log.consumed_fraction,
        source=log.source,
        status=log.status,  # type: ignore[arg-type]
        nutrients=Nutrients(**{k: getattr(log, k) for k in NUTRIENT_KEYS}),
        confidence=log.confidence,  # type: ignore[arg-type]
        data_source=snap.get("data_source"),
        place=snap.get("place"),
        created_at=log.created_at,
        updated_at=log.updated_at,
    )


def to_out_logged(db: Session, log: FoodLog) -> FoodLogOut:
    """For food that was just logged: adds health alerts."""
    out = to_out(log)
    if log.status == "confirmed" and health_alerts.allowed_for(db, log.user_id):
        out.health_alerts = health_alerts.for_log(log)
    return out

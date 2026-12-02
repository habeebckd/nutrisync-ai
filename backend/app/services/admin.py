"""Admin operations. Every change is written to the audit log."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.models.admin import AIUsage, AuditLog, FeatureFlag, SafetyRule
from app.models.food import Food, FoodAllergen
from app.models.logs import FoodLog
from app.models.order import Order
from app.models.recipe import Recipe
from app.models.user import User
from app.schemas.admin import AdminFoodIn, AdminFoodPatch, FeatureFlagIn, SafetyRuleIn
from app.seed.loader import slugify
from app.services.audit import record_audit

ADMIN_SOURCE = "admin_entry"
REQUIRED = {"name", "category", "diet_type", "state", "data_source", "confidence", "allergen_status", "is_active"}
VALUES = {
    "kcal_100g", "protein_100g", "carbs_100g", "fat_100g", "fibre_100g", "sodium_mg_100g", "sugar_100g",
}  # fmt: skip


def _apply_food(food: Food, changes: dict[str, Any]) -> None:
    allergens = changes.pop("allergens", None)
    for key, value in changes.items():
        setattr(food, key, value)
    if allergens is not None:
        existing = {a.allergen_code: a for a in food.allergens}
        wanted = {a["allergen_code"]: a["presence"] for a in allergens}
        for code, row in existing.items():
            if code not in wanted:
                food.allergens.remove(row)
        for code, presence in wanted.items():
            if code in existing:
                existing[code].presence = presence
            else:
                food.allergens.append(FoodAllergen(allergen_code=code, presence=presence))
    if food.confidence == "verified":
        if food.data_source == ADMIN_SOURCE:
            raise ValidationFailed("Verified values need a named data_source")
        food.verified_at = food.verified_at or datetime.now(UTC)
    else:
        food.verified_at = None


def _check_nulls(changes: dict[str, Any]) -> None:
    nulls = sorted(k for k in REQUIRED & set(changes) if changes[k] is None)
    if nulls:
        raise ValidationFailed("These fields cannot be null", {"fields": nulls})


def _unique_slug(db: Session, name: str) -> str:
    slug = slugify(name)
    if not slug:
        raise ValidationFailed("name must contain letters or digits")
    if db.scalar(select(Food.id).where(Food.slug == slug)) is not None:
        raise Conflict("A food with this name already exists")
    return slug


def list_foods(db: Session, q: str | None) -> list[Food]:
    stmt = select(Food).order_by(Food.name)
    if q and q.strip():
        stmt = stmt.where(func.lower(Food.name).contains(q.strip().lower(), autoescape=True))
    return list(db.scalars(stmt))


def create_food(db: Session, actor: User, data: AdminFoodIn, ip: str | None) -> Food:
    changes = data.model_dump(exclude_unset=True, exclude={"id"})
    defaults = {
        "category": "main",
        "state": "prepared",
        "data_source": ADMIN_SOURCE,
        "confidence": "estimated" if changes.get("kcal_100g") is not None else "unknown",
        "allergen_status": "unknown",
        "is_active": True,
    }
    changes = {**defaults, **{k: v for k, v in changes.items() if v is not None}}
    food = Food(slug=_unique_slug(db, data.name))
    _apply_food(food, changes)
    db.add(food)
    db.flush()
    record_audit(db, "admin.food_created", actor_user_id=actor.id, entity="food", entity_id=food.id, ip=ip)
    db.commit()
    return food


def update_food(db: Session, actor: User, food_id: uuid.UUID, data: AdminFoodPatch, ip: str | None) -> Food:
    food = db.get(Food, food_id)
    if food is None:
        raise NotFound("Food not found")
    changes = data.model_dump(exclude_unset=True, exclude={"id"})
    _check_nulls(changes)
    edited = any(k in changes and changes[k] != getattr(food, k) for k in VALUES)
    if edited and food.confidence == "verified" and "confidence" not in changes:
        changes["confidence"] = "estimated"  # edited values are no longer the verified ones
    if edited and "data_source" not in changes:
        changes["data_source"] = ADMIN_SOURCE
    fields = sorted(changes)
    _apply_food(food, changes)
    record_audit(
        db, "admin.food_updated", actor_user_id=actor.id, entity="food", entity_id=food.id,
        meta={"fields": fields}, ip=ip,
    )  # fmt: skip
    db.commit()
    return food


def list_rules(db: Session) -> list[SafetyRule]:
    return list(db.scalars(select(SafetyRule).order_by(SafetyRule.created_at.desc())))


def create_rule(db: Session, actor: User, data: SafetyRuleIn, ip: str | None) -> SafetyRule:
    rule = SafetyRule(**data.model_dump(), status="draft", created_by=actor.id)
    db.add(rule)
    db.flush()
    record_audit(
        db, "admin.safety_rule_created", actor_user_id=actor.id, entity="safety_rule", entity_id=rule.id, ip=ip
    )
    db.commit()
    return rule


def approve_rule(db: Session, actor: User, rule_id: uuid.UUID, ip: str | None) -> SafetyRule:
    rule = db.get(SafetyRule, rule_id)
    if rule is None:
        raise NotFound("Safety rule not found")
    if rule.created_by == actor.id:
        raise Forbidden("You cannot approve a rule you created")
    if rule.status != "draft":
        raise Conflict("Only draft rules can be approved", {"status": rule.status})
    now = datetime.now(UTC)
    rule.status = "approved"
    rule.approved_by = actor.id
    rule.approved_at = now
    rule.verified_at = now
    record_audit(
        db, "admin.safety_rule_approved", actor_user_id=actor.id, entity="safety_rule", entity_id=rule.id, ip=ip
    )
    db.commit()
    return rule


def list_flags(db: Session) -> list[FeatureFlag]:
    return list(db.scalars(select(FeatureFlag).order_by(FeatureFlag.key)))


def put_flags(db: Session, actor: User, flags: list[FeatureFlagIn], ip: str | None) -> list[FeatureFlag]:
    for data in flags:
        flag = db.get(FeatureFlag, data.key)
        if flag is None:
            flag = FeatureFlag(key=data.key)
            db.add(flag)
        flag.enabled = data.enabled
        if "description" in data.model_fields_set:
            flag.description = data.description
        db.flush()
        record_audit(
            db, "admin.feature_flag_set", actor_user_id=actor.id, entity="feature_flag", entity_id=data.key,
            meta={"enabled": data.enabled}, ip=ip,
        )  # fmt: skip
    db.commit()
    return list_flags(db)


def page_of(db: Session, model: type[AuditLog] | type[AIUsage], page: int, size: int) -> tuple[list[Any], int]:
    total = db.scalar(select(func.count()).select_from(model)) or 0
    rows = db.scalars(select(model).order_by(model.created_at.desc(), model.id).offset((page - 1) * size).limit(size))
    return list(rows), total


def stats(db: Session) -> dict[str, int]:
    """Aggregate counts only."""

    def count(model: Any, *where: Any) -> int:
        return db.scalar(select(func.count()).select_from(model).where(*where)) or 0

    return {
        "users_active": count(User, User.is_active.is_(True), User.deleted_at.is_(None)),
        "users_deleted": count(User, User.deleted_at.is_not(None)),
        "foods": count(Food, Food.is_active.is_(True)),
        "recipes": count(Recipe),
        "food_logs_confirmed": count(FoodLog, FoodLog.status == "confirmed"),
        "orders": count(Order),
        "safety_rules_draft": count(SafetyRule, SafetyRule.status == "draft"),
        "safety_rules_approved": count(SafetyRule, SafetyRule.status == "approved"),
        "ai_requests": count(AIUsage),
    }

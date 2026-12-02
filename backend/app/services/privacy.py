"""Data export, account deletion and the later purge."""

from __future__ import annotations

import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.ai.assistant import conversations
from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.models.admin import AIUsage, NotificationPreference, PushSubscription, ReminderDelivery
from app.models.logs import BodyMetric, FavouriteMeal, FoodLog, WaterLog
from app.models.nutrition import NutritionTarget
from app.models.order import Order, ProviderConnection
from app.models.profile import Consent, HealthProfile, MealSchedule, Profile, UserAllergy
from app.models.recipe import GroceryItem, GroceryList, MealPlan, MealPlanItem, PantryItem, Recipe, RecipeIngredient
from app.models.user import RefreshToken, User
from app.services.audit import record_audit
from app.services.profile import health_out

# Tables with a user_id column. Refresh tokens are credentials, so they are not exported.
EXPORTED: tuple[type[Base], ...] = (
    Profile, MealSchedule, UserAllergy, Consent, NutritionTarget, FoodLog, FavouriteMeal, WaterLog, BodyMetric,
    PantryItem, GroceryList, MealPlan, ProviderConnection, Order, NotificationPreference, AIUsage,
)  # fmt: skip
CHILDREN: tuple[tuple[type[Base], str, type[Base]], ...] = (
    (GroceryItem, "list_id", GroceryList),
    (MealPlanItem, "plan_id", MealPlan),
)
HIDDEN_COLUMNS = {"token_enc", "external_user_hash", "idempotency_key", "password_hash"}


def _row(obj: Base) -> dict[str, Any]:
    columns = obj.__mapper__.column_attrs
    return {c.key: getattr(obj, c.key) for c in columns if c.key not in HIDDEN_COLUMNS}


def export_data(db: Session, user: User) -> dict[str, Any]:
    data: dict[str, Any] = {
        "exported_at": datetime.now(UTC),
        "user": _row(user),
        "health_profile": health_out(db, user.id).model_dump(),
    }
    for model in EXPORTED:
        data[model.__tablename__] = [
            _row(r) for r in db.scalars(select(model).where(model.user_id == user.id))  # type: ignore[attr-defined]
        ]
    for child, fk, parent in CHILDREN:
        owned = select(parent.id).where(parent.user_id == user.id)  # type: ignore[attr-defined]
        data[child.__tablename__] = [_row(r) for r in db.scalars(select(child).where(getattr(child, fk).in_(owned)))]
    own_recipes = list(db.scalars(select(Recipe).where(Recipe.owner_user_id == user.id)))
    data["recipes"] = [_row(r) for r in own_recipes]
    data["recipe_ingredients"] = [
        _row(i)
        for i in db.scalars(select(RecipeIngredient).where(RecipeIngredient.recipe_id.in_([r.id for r in own_recipes])))
    ]
    return data


def delete_account(db: Session, user: User, ip: str | None) -> None:
    """Soft delete. Access, health data, identity and provider links go now; the rest at purge."""
    now = datetime.now(UTC)
    for model in (RefreshToken, HealthProfile, UserAllergy, ProviderConnection, PushSubscription, ReminderDelivery):
        db.execute(delete(model).where(model.user_id == user.id))
    db.execute(update(Consent).where(Consent.user_id == user.id, Consent.revoked_at.is_(None)).values(revoked_at=now))
    user.is_active = False
    user.deleted_at = now
    user.email = f"deleted-{user.id}@deleted.invalid"
    user.full_name = "Deleted user"
    user.role = "user"
    user.password_hash = hash_password(secrets.token_urlsafe(32))
    record_audit(db, "account.deleted", actor_user_id=user.id, entity="user", entity_id=user.id, ip=ip)
    db.commit()
    conversations.forget_user(user.id)


def purge_deleted_accounts(db: Session, now: datetime | None = None) -> int:
    """Hard-delete accounts past retention; foreign keys cascade to all private rows."""
    cutoff = (now or datetime.now(UTC)) - timedelta(days=get_settings().account_purge_days)
    ids: list[uuid.UUID] = list(
        db.scalars(select(User.id).where(User.deleted_at.is_not(None), User.deleted_at <= cutoff))
    )
    for user_id in ids:
        db.execute(delete(User).where(User.id == user_id))
        record_audit(db, "account.purged", actor_user_id=None, entity="user", entity_id=user_id)
    db.commit()
    return len(ids)

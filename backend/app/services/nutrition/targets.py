"""Target generation and versioning (persisted, immutable rows)."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFound, ValidationFailed
from app.models.nutrition import NutritionTarget
from app.models.profile import Profile
from app.models.user import User
from app.schemas.targets import ProfessionalTargetIn
from app.services.nutrition.formulas import TargetInputs, compute_targets
from app.services.nutrition.supervision import SUPERVISION_NOTICE, age_on
from app.services.profile import ensure_profile, local_today, supervision_for

REQUIRED_FOR_TARGETS = ("birth_date", "height_cm", "weight_kg", "activity_level", "goal")
REQUIRED_FOR_ONBOARDING = (*REQUIRED_FOR_TARGETS, "diet_type", "timezone")


def missing_fields(profile: Profile, required: tuple[str, ...]) -> list[str]:
    return [f for f in required if getattr(profile, f) in (None, "")]


def _next_version(db: Session, user_id: object) -> int:
    current = db.scalar(select(func.max(NutritionTarget.version)).where(NutritionTarget.user_id == user_id))
    return (current or 0) + 1


def create_calculated_target(db: Session, user: User) -> NutritionTarget:
    profile = ensure_profile(db, user)
    missing = missing_fields(profile, REQUIRED_FOR_TARGETS)
    if missing:
        raise ValidationFailed("Profile is missing fields required for targets", {"missing_fields": missing})
    assert profile.birth_date and profile.height_cm and profile.weight_kg
    assert profile.activity_level and profile.goal
    supervision = supervision_for(db, user.id)
    reason = None
    if supervision.requires_supervision:
        reason = " ".join([*supervision.reasons, SUPERVISION_NOTICE])
    result = compute_targets(
        TargetInputs(
            weight_kg=profile.weight_kg,
            height_cm=profile.height_cm,
            age=age_on(profile.birth_date, local_today(profile)),
            sex=profile.sex_for_calculation,
            activity_level=profile.activity_level,
            goal=profile.goal,
        ),
        restricted=supervision.requires_supervision,
        restriction_reason=reason,
    )
    target = NutritionTarget(
        user_id=user.id,
        version=_next_version(db, user.id),
        effective_from=datetime.now(UTC),
        formula=result.formula,
        inputs=result.inputs,
        assumptions=result.assumptions,
        bmr_kcal=result.bmr_kcal,
        tdee_kcal=result.tdee_kcal,
        energy_kcal=result.energy_kcal,
        protein_g=result.protein_g,
        carbs_g=result.carbs_g,
        fat_g=result.fat_g,
        fibre_g=result.fibre_g,
        water_ml=result.water_ml,
        restricted=result.restricted,
        restriction_reason=result.restriction_reason,
    )
    db.add(target)
    db.flush()
    return target


def create_professional_target(db: Session, user: User, data: ProfessionalTargetIn) -> NutritionTarget:
    assumptions = ["Targets entered from a doctor or dietitian; they take precedence over calculated targets."]
    if data.note:
        assumptions.append(f"Note: {data.note}")
    target = NutritionTarget(
        user_id=user.id,
        version=_next_version(db, user.id),
        effective_from=datetime.now(UTC),
        formula="professional",
        inputs={"source": "professional"},
        assumptions=assumptions,
        bmr_kcal=None,
        tdee_kcal=None,
        energy_kcal=data.energy_kcal,
        protein_g=data.protein_g,
        carbs_g=data.carbs_g,
        fat_g=data.fat_g,
        fibre_g=data.fibre_g,
        water_ml=data.water_ml,
        restricted=False,
        restriction_reason=None,
    )
    db.add(target)
    db.flush()
    return target


def current_target(db: Session, user_id: object) -> NutritionTarget | None:
    """Professional targets always win; otherwise the newest version."""
    professional = db.scalar(
        select(NutritionTarget)
        .where(NutritionTarget.user_id == user_id, NutritionTarget.formula == "professional")
        .order_by(NutritionTarget.version.desc())
        .limit(1)
    )
    if professional is not None:
        return professional
    return db.scalar(
        select(NutritionTarget)
        .where(NutritionTarget.user_id == user_id)
        .order_by(NutritionTarget.version.desc())
        .limit(1)
    )


def require_current_target(db: Session, user_id: object) -> NutritionTarget:
    target = current_target(db, user_id)
    if target is None:
        raise NotFound("No nutrition target yet; complete onboarding first")
    return target


def target_history(db: Session, user_id: object) -> list[NutritionTarget]:
    return list(
        db.scalars(
            select(NutritionTarget).where(NutritionTarget.user_id == user_id).order_by(NutritionTarget.version.desc())
        )
    )


def complete_onboarding(db: Session, user: User) -> tuple[Profile, NutritionTarget]:
    profile = ensure_profile(db, user)
    missing = missing_fields(profile, REQUIRED_FOR_ONBOARDING)
    if missing:
        raise ValidationFailed("Onboarding is missing required fields", {"missing_fields": missing})
    target = create_calculated_target(db, user)
    if profile.onboarding_completed_at is None:
        profile.onboarding_completed_at = datetime.now(UTC)
    profile.onboarding_step = "completed"
    db.commit()
    db.refresh(profile)
    return profile, target

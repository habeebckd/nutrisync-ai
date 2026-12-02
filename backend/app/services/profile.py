"""Profile, meal schedule, health profile and allergy services."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConsentRequired, ValidationFailed
from app.core.security import decrypt_field, encrypt_field
from app.models.profile import Consent, HealthProfile, MealSchedule, Profile, UserAllergy
from app.models.user import User
from app.schemas.profile import AllergyItem, HealthProfileIn, HealthProfileOut, MealWindow, ProfileOut, ProfilePatch
from app.services.audit import record_audit
from app.services.nutrition.supervision import (
    SupervisionInput,
    SupervisionResult,
    age_on,
    bmi,
    evaluate_supervision,
)

DEFAULT_MEAL_WINDOWS: list[tuple[str, time, time, bool]] = [
    ("breakfast", time(7, 0), time(10, 0), True),
    ("mid_morning", time(10, 0), time(12, 0), True),
    ("lunch", time(12, 0), time(15, 0), True),
    ("evening_snack", time(15, 0), time(18, 30), True),
    ("dinner", time(18, 30), time(22, 0), True),
    ("late_night", time(22, 0), time(2, 0), True),
]


# ------------------------------------------------------------------ profile


def ensure_profile(db: Session, user: User) -> Profile:
    profile = db.get(Profile, user.id)
    if profile is None:
        profile = Profile(
            user_id=user.id,
            timezone=get_settings().default_timezone,
            cuisines=[],
            liked_foods=[],
            disliked_foods=[],
        )
        db.add(profile)
        for period, start, end, enabled in DEFAULT_MEAL_WINDOWS:
            db.add(MealSchedule(user_id=user.id, meal_period=period, start_time=start, end_time=end, enabled=enabled))
        db.flush()
    return profile


def profile_out(profile: Profile) -> ProfileOut:
    out = ProfileOut.model_validate(profile)
    out.onboarding_completed = profile.onboarding_completed_at is not None
    return out


_LIST_FIELDS = {"cuisines", "liked_foods", "disliked_foods"}


def patch_profile(db: Session, user: User, data: ProfilePatch) -> Profile:
    profile = ensure_profile(db, user)
    for key, value in data.model_dump(exclude_unset=True).items():
        if key in _LIST_FIELDS and value is None:
            value = []
        if key == "timezone" and value is None:
            value = get_settings().default_timezone
        setattr(profile, key, value)
    db.flush()
    refresh_supervision_flag(db, user.id)
    db.commit()
    db.refresh(profile)
    return profile


def user_zone(profile: Profile | None) -> ZoneInfo:
    tz = (profile.timezone if profile else None) or get_settings().default_timezone
    return ZoneInfo(tz)


def local_today(profile: Profile | None, now: datetime | None = None) -> date:
    now = now or datetime.now(UTC)
    return now.astimezone(user_zone(profile)).date()


# ------------------------------------------------------------------ meal schedule


def get_meal_schedule(db: Session, user_id: uuid.UUID) -> list[MealSchedule]:
    rows = db.scalars(select(MealSchedule).where(MealSchedule.user_id == user_id)).all()
    order = {p: i for i, (p, *_rest) in enumerate(DEFAULT_MEAL_WINDOWS)}
    return sorted(rows, key=lambda r: order.get(r.meal_period, 99))


def _minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def window_minutes(start: time, end: time) -> set[int]:
    """Minutes of the day covered by [start, end); windows may cross midnight."""
    s, e = _minutes(start), _minutes(end)
    if s < e:
        return set(range(s, e))
    return set(range(s, 1440)) | set(range(0, e))


def replace_meal_schedule(db: Session, user_id: uuid.UUID, windows: list[MealWindow]) -> list[MealSchedule]:
    periods = [w.meal_period for w in windows]
    if len(periods) != len(set(periods)):
        raise ValidationFailed("Each meal_period may appear only once", {"field": "meal_period"})
    covered: dict[int, str] = {}
    for w in windows:
        if w.start_time == w.end_time:
            raise ValidationFailed("start_time and end_time must differ", {"meal_period": w.meal_period})
        if not w.enabled:
            continue
        for minute in window_minutes(w.start_time, w.end_time):
            if minute in covered:
                raise ValidationFailed(
                    "Enabled meal windows must not overlap",
                    {"meal_periods": sorted({covered[minute], w.meal_period})},
                )
            covered[minute] = w.meal_period
    db.execute(delete(MealSchedule).where(MealSchedule.user_id == user_id))
    for w in windows:
        db.add(
            MealSchedule(
                user_id=user_id,
                meal_period=w.meal_period,
                start_time=w.start_time,
                end_time=w.end_time,
                enabled=w.enabled,
            )
        )
    db.commit()
    return get_meal_schedule(db, user_id)


# ------------------------------------------------------------------ supervision


def supervision_for(db: Session, user_id: uuid.UUID) -> SupervisionResult:
    profile = db.get(Profile, user_id)
    health = db.get(HealthProfile, user_id)
    age = age_on(profile.birth_date, local_today(profile)) if profile and profile.birth_date else None
    body_mass_index = (
        bmi(profile.weight_kg, profile.height_cm) if profile and profile.weight_kg and profile.height_cm else None
    )
    return evaluate_supervision(
        SupervisionInput(
            age=age,
            bmi=body_mass_index,
            goal=profile.goal if profile else None,
            is_pregnant=bool(health and health.is_pregnant),
            is_breastfeeding=bool(health and health.is_breastfeeding),
            eating_disorder_history=bool(health and health.eating_disorder_history),
            has_medical_conditions=bool(health and health.conditions_enc),
        )
    )


def refresh_supervision_flag(db: Session, user_id: uuid.UUID) -> SupervisionResult:
    result = supervision_for(db, user_id)
    health = db.get(HealthProfile, user_id)
    if health is not None:
        health.requires_supervision = result.requires_supervision
    return result


# ------------------------------------------------------------------ health profile


def _active_consent(db: Session, user_id: uuid.UUID, consent_type: str) -> Consent | None:
    return db.scalar(
        select(Consent).where(
            Consent.user_id == user_id,
            Consent.consent_type == consent_type,
            Consent.revoked_at.is_(None),
        )
    )


def health_out(db: Session, user_id: uuid.UUID) -> HealthProfileOut:
    health = db.get(HealthProfile, user_id)
    supervision = supervision_for(db, user_id)
    if health is None:
        return HealthProfileOut(
            consent_given=False,
            consent_version=None,
            consent_given_at=None,
            conditions=None,
            medications=None,
            clinician_instructions=None,
            is_pregnant=False,
            is_breastfeeding=False,
            eating_disorder_history=False,
            requires_supervision=supervision.requires_supervision,
            updated_at=None,
        )
    return HealthProfileOut(
        consent_given=health.consent_given_at is not None,
        consent_version=health.consent_version,
        consent_given_at=health.consent_given_at,
        conditions=decrypt_field(health.conditions_enc),
        medications=decrypt_field(health.medications_enc),
        clinician_instructions=decrypt_field(health.clinician_instructions_enc),
        is_pregnant=health.is_pregnant,
        is_breastfeeding=health.is_breastfeeding,
        eating_disorder_history=health.eating_disorder_history,
        requires_supervision=supervision.requires_supervision,
        updated_at=health.updated_at,
    )


def put_health_profile(db: Session, user: User, data: HealthProfileIn, ip: str | None) -> HealthProfileOut:
    if data.has_sensitive_data() and not data.consent:
        raise ConsentRequired(
            "Storing health information requires explicit consent (send consent: true)",
            {"consent_type": "health_data", "consent_version": get_settings().consent_version},
        )
    health = db.get(HealthProfile, user.id)
    if health is None:
        health = HealthProfile(user_id=user.id)
        db.add(health)
    if data.consent:
        version = get_settings().consent_version
        consent = _active_consent(db, user.id, "health_data")
        if consent is None or consent.version != version:
            if consent is not None:
                consent.revoked_at = datetime.now(UTC)
            db.add(Consent(user_id=user.id, consent_type="health_data", version=version))
            health.consent_given_at = datetime.now(UTC)
            health.consent_version = version
        elif health.consent_given_at is None:
            health.consent_given_at = consent.granted_at
            health.consent_version = consent.version
    health.conditions_enc = encrypt_field((data.conditions or "").strip() or None)
    health.medications_enc = encrypt_field((data.medications or "").strip() or None)
    health.clinician_instructions_enc = encrypt_field((data.clinician_instructions or "").strip() or None)
    health.is_pregnant = data.is_pregnant
    health.is_breastfeeding = data.is_breastfeeding
    health.eating_disorder_history = data.eating_disorder_history
    db.flush()
    refresh_supervision_flag(db, user.id)
    record_audit(db, "health_profile.updated", actor_user_id=user.id, entity="health_profile", entity_id=user.id, ip=ip)
    db.commit()
    return health_out(db, user.id)


def delete_health_profile(db: Session, user: User, ip: str | None) -> None:
    health = db.get(HealthProfile, user.id)
    if health is not None:
        health.conditions_enc = None
        health.medications_enc = None
        health.clinician_instructions_enc = None
        health.is_pregnant = False
        health.is_breastfeeding = False
        health.eating_disorder_history = False
        health.consent_given_at = None
        health.consent_version = None
        health.requires_supervision = False
    now = datetime.now(UTC)
    for consent in db.scalars(
        select(Consent).where(
            Consent.user_id == user.id, Consent.consent_type == "health_data", Consent.revoked_at.is_(None)
        )
    ):
        consent.revoked_at = now
    db.flush()
    refresh_supervision_flag(db, user.id)
    record_audit(db, "health_profile.deleted", actor_user_id=user.id, entity="health_profile", entity_id=user.id, ip=ip)
    db.commit()


# ------------------------------------------------------------------ allergies


def get_allergies(db: Session, user_id: uuid.UUID) -> list[UserAllergy]:
    return list(
        db.scalars(select(UserAllergy).where(UserAllergy.user_id == user_id).order_by(UserAllergy.allergen_code))
    )


def replace_allergies(db: Session, user_id: uuid.UUID, items: list[AllergyItem]) -> list[UserAllergy]:
    codes = [i.allergen_code for i in items]
    if len(codes) != len(set(codes)):
        raise ValidationFailed("Each allergen_code may appear only once", {"field": "allergen_code"})
    db.execute(delete(UserAllergy).where(UserAllergy.user_id == user_id))
    for item in items:
        db.add(UserAllergy(user_id=user_id, allergen_code=item.allergen_code, severity=item.severity, notes=item.notes))
    db.commit()
    return get_allergies(db, user_id)

from __future__ import annotations

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.targets import NutritionTargetOut, OnboardingResult, ProfessionalTargetIn
from app.services.audit import record_audit
from app.services.nutrition import targets as target_service
from app.services.profile import profile_out

router = APIRouter(prefix="/targets", tags=["targets"])
onboarding_router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("/current", response_model=NutritionTargetOut)
def get_current(user: CurrentUser, db: DbSession) -> NutritionTargetOut:
    return NutritionTargetOut.model_validate(target_service.require_current_target(db, user.id))


@router.get("/history", response_model=list[NutritionTargetOut])
def get_history(user: CurrentUser, db: DbSession) -> list[NutritionTargetOut]:
    return [NutritionTargetOut.model_validate(t) for t in target_service.target_history(db, user.id)]


@router.post("/recalculate", response_model=NutritionTargetOut, status_code=status.HTTP_201_CREATED)
def recalculate(user: CurrentUser, db: DbSession) -> NutritionTargetOut:
    target = target_service.create_calculated_target(db, user)
    db.commit()
    return NutritionTargetOut.model_validate(target)


@router.post("/professional", response_model=NutritionTargetOut, status_code=status.HTTP_201_CREATED)
def professional(body: ProfessionalTargetIn, user: CurrentUser, db: DbSession) -> NutritionTargetOut:
    target = target_service.create_professional_target(db, user, body)
    record_audit(db, "targets.professional_set", actor_user_id=user.id, entity="nutrition_target", entity_id=target.id)
    db.commit()
    return NutritionTargetOut.model_validate(target)


@onboarding_router.post("/complete-onboarding", response_model=OnboardingResult)
def complete_onboarding(user: CurrentUser, db: DbSession) -> OnboardingResult:
    profile, target = target_service.complete_onboarding(db, user)
    return OnboardingResult(profile=profile_out(profile), target=NutritionTargetOut.model_validate(target))

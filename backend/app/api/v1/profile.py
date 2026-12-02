from __future__ import annotations

from fastapi import APIRouter, Request, Response, status

from app.api.deps import CurrentUser, DbSession, client_ip
from app.schemas.profile import AllergyItem, HealthProfileIn, HealthProfileOut, MealWindow, ProfileOut, ProfilePatch
from app.services import profile as profile_service

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("", response_model=ProfileOut)
def get_profile(user: CurrentUser, db: DbSession) -> ProfileOut:
    profile = profile_service.ensure_profile(db, user)
    db.commit()
    return profile_service.profile_out(profile)


@router.patch("", response_model=ProfileOut)
def patch_profile(body: ProfilePatch, user: CurrentUser, db: DbSession) -> ProfileOut:
    return profile_service.profile_out(profile_service.patch_profile(db, user, body))


@router.get("/meal-schedule", response_model=list[MealWindow])
def get_meal_schedule(user: CurrentUser, db: DbSession) -> list[MealWindow]:
    rows = profile_service.get_meal_schedule(db, user.id)
    return [MealWindow.model_validate(r, from_attributes=True) for r in rows]


@router.put("/meal-schedule", response_model=list[MealWindow])
def put_meal_schedule(body: list[MealWindow], user: CurrentUser, db: DbSession) -> list[MealWindow]:
    rows = profile_service.replace_meal_schedule(db, user.id, body)
    return [MealWindow.model_validate(r, from_attributes=True) for r in rows]


@router.get("/health", response_model=HealthProfileOut)
def get_health(user: CurrentUser, db: DbSession) -> HealthProfileOut:
    return profile_service.health_out(db, user.id)


@router.put("/health", response_model=HealthProfileOut)
def put_health(body: HealthProfileIn, user: CurrentUser, db: DbSession, request: Request) -> HealthProfileOut:
    return profile_service.put_health_profile(db, user, body, client_ip(request))


@router.delete("/health", status_code=status.HTTP_204_NO_CONTENT)
def delete_health(user: CurrentUser, db: DbSession, request: Request) -> Response:
    profile_service.delete_health_profile(db, user, client_ip(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/allergies", response_model=list[AllergyItem])
def get_allergies(user: CurrentUser, db: DbSession) -> list[AllergyItem]:
    return [AllergyItem.model_validate(a, from_attributes=True) for a in profile_service.get_allergies(db, user.id)]


@router.put("/allergies", response_model=list[AllergyItem])
def put_allergies(body: list[AllergyItem], user: CurrentUser, db: DbSession) -> list[AllergyItem]:
    rows = profile_service.replace_allergies(db, user.id, body)
    return [AllergyItem.model_validate(a, from_attributes=True) for a in rows]

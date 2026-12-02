from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.schemas.common import MealPeriod
from app.schemas.recommendation import RecommendationResponse
from app.services.recommendation.engine import recommend

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.get("", response_model=RecommendationResponse)
def get_recommendations(
    user: CurrentUser,
    db: DbSession,
    meal_period: MealPeriod | None = None,
    mode: Literal["all", "order", "cook"] = "all",
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> RecommendationResponse:
    return recommend(db, user, meal_period=meal_period, mode=mode, limit=limit)

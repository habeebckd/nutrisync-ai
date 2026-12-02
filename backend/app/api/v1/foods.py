from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import CurrentUser, DbSession
from app.api.pagination import PageParams, page_params
from app.schemas.common import DietType, Page
from app.schemas.food import FoodDetail, FoodSummary
from app.services import foods as food_service

router = APIRouter(prefix="/foods", tags=["foods"])


@router.get("", response_model=Page[FoodSummary])
def list_foods(
    _: CurrentUser,
    db: DbSession,
    paging: Annotated[PageParams, Depends(page_params)],
    q: Annotated[str | None, Query(max_length=100)] = None,
    diet_type: DietType | None = None,
    category: Annotated[str | None, Query(max_length=50)] = None,
) -> Page[FoodSummary]:
    foods = food_service.search_foods(db, q=q, diet_type=diet_type, category=category)
    return Page[FoodSummary](
        items=[food_service.to_summary(f) for f in paging.slice(foods)],
        page=paging.page,
        page_size=paging.page_size,
        total=len(foods),
    )


@router.get("/{food_id}", response_model=FoodDetail)
def get_food(food_id: uuid.UUID, _: CurrentUser, db: DbSession) -> FoodDetail:
    return food_service.to_detail(food_service.get_food(db, food_id))

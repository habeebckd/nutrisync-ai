from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import CurrentUser, DbSession
from app.api.pagination import PageParams, page_params
from app.schemas.common import DietType, Nutrients, Page
from app.schemas.barcode import BarcodeProduct
from app.schemas.food import FoodDetail, FoodImageOut, FoodSummary
from app.schemas.safety import SafetyResultOut
from app.services import barcode as barcode_service
from app.services import food_images
from app.services import foods as food_service
from app.services.safety import engine as safety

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


@router.get("/barcode/{code}", response_model=BarcodeProduct)
def barcode_lookup(code: str, user: CurrentUser, db: DbSession) -> BarcodeProduct:
    product = barcode_service.lookup(code)
    item = product.safety_item()
    return BarcodeProduct(
        barcode=product.barcode,
        name=product.name,
        brand=product.brand,
        per_100=Nutrients(**product.per_100),
        confidence=product.confidence,  # type: ignore[arg-type]
        data_source=barcode_service.SOURCE,
        attribution=barcode_service.ATTRIBUTION,
        safety=SafetyResultOut(**safety.result_out(item, safety.evaluate(item, safety.build_context(db, user)))),
    )


@router.get("/{food_id}", response_model=FoodDetail)
def get_food(food_id: uuid.UUID, _: CurrentUser, db: DbSession) -> FoodDetail:
    return food_service.to_detail(food_service.get_food(db, food_id))


@router.get("/{food_id}/image", response_model=FoodImageOut)
def food_image(food_id: uuid.UUID, _: CurrentUser, db: DbSession) -> FoodImageOut:
    food = food_service.get_food(db, food_id)
    name, category = food.name, food.category
    db.close()  # do not hold a database connection while searching
    return food_images.find(name, category)


@router.get("/{food_id}/safety", response_model=SafetyResultOut)
def food_safety(food_id: uuid.UUID, user: CurrentUser, db: DbSession) -> SafetyResultOut:
    item = safety.item_from_food(food_service.get_food(db, food_id))
    return SafetyResultOut(**safety.result_out(item, safety.evaluate(item, safety.build_context(db, user))))

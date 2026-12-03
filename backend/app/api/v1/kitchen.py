"""Recipes, pantry, grocery lists and meal plans."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession
from app.core.errors import NotFound, ValidationFailed
from app.models.recipe import GroceryItem, GroceryList, PantryItem
from app.schemas.common import DietType
from app.schemas.food import FoodImageOut, FoodLogOut
from app.schemas.kitchen import (
    FromRecipeIn,
    GroceryItemOut,
    GroceryItemPatch,
    GroceryListIn,
    GroceryListOut,
    MealPlanIn,
    MealPlanOut,
    PantryIn,
    PantryOut,
    PantryPatch,
    RecipeDetail,
    RecipeLogIn,
    RecipeSummary,
)
from app.services import food_images, meal_plans, recipes
from app.services.foods import get_food, lookup_by_name
from app.services.ledger import logs as log_service

recipes_router = APIRouter(prefix="/recipes", tags=["recipes"])
pantry_router = APIRouter(prefix="/pantry", tags=["pantry"])
grocery_router = APIRouter(prefix="/grocery-lists", tags=["grocery"])
plans_router = APIRouter(prefix="/meal-plans", tags=["meal-plans"])


@recipes_router.get("", response_model=list[RecipeSummary])
def list_recipes(
    user: CurrentUser,
    db: DbSession,
    q: Annotated[str | None, Query(max_length=100)] = None,
    diet_type: DietType | None = None,
    max_minutes: Annotated[int | None, Query(ge=1, le=1440)] = None,
    use_pantry: bool = False,
) -> list[RecipeSummary]:
    return recipes.list_recipes(db, user, q=q, diet_type=diet_type, max_minutes=max_minutes, use_pantry=use_pantry)


@recipes_router.get("/{recipe_id}", response_model=RecipeDetail)
def get_recipe(
    recipe_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    servings: Annotated[float | None, Query(gt=0, le=100)] = None,
) -> RecipeDetail:
    return recipes.recipe_detail(db, user, recipe_id, servings)


@recipes_router.get("/{recipe_id}/image", response_model=FoodImageOut)
def recipe_image(recipe_id: uuid.UUID, user: CurrentUser, db: DbSession) -> FoodImageOut:
    recipe = recipes.get_recipe(db, user, recipe_id)
    title, personal = recipe.title, recipe.owner_user_id is not None
    db.close()  # do not hold a database connection while searching
    return FoodImageOut(image=None, retry=False) if personal else food_images.find(title)


@recipes_router.post("/{recipe_id}/log", response_model=FoodLogOut, status_code=status.HTTP_201_CREATED)
def log_recipe(
    recipe_id: uuid.UUID, body: RecipeLogIn, user: CurrentUser, db: DbSession, acknowledge_allergens: bool = False
) -> FoodLogOut:
    recipe = recipes.get_recipe(db, user, recipe_id)
    item = recipes.safety_item(recipe, recipes.recipe_foods(db, recipe))
    log_service.require_allergy_ack(db, user, [item], acknowledge_allergens)
    log = recipes.log_servings(db, user, recipe, body)
    db.commit()
    return log_service.to_out_logged(db, log)


# ------------------------------------------------------------------ pantry


def _pantry_item(db: Session, user_id: uuid.UUID, item_id: uuid.UUID) -> PantryItem:
    item = db.get(PantryItem, item_id)
    if item is None or item.user_id != user_id:
        raise NotFound("Pantry item not found")
    return item


@pantry_router.get("", response_model=list[PantryOut])
def list_pantry(user: CurrentUser, db: DbSession) -> list[PantryItem]:
    return list(db.scalars(select(PantryItem).where(PantryItem.user_id == user.id).order_by(PantryItem.name)))


@pantry_router.post("", response_model=PantryOut, status_code=status.HTTP_201_CREATED)
def add_pantry(body: PantryIn, user: CurrentUser, db: DbSession) -> PantryItem:
    food = get_food(db, body.food_id) if body.food_id else lookup_by_name(db, body.name or "")
    item = PantryItem(
        user_id=user.id,
        food_id=food.id if food else None,
        name=(body.name or "").strip() or (food.name if food else ""),
        quantity=body.quantity,
        unit=body.unit,
        expires_on=body.expires_on,
    )
    db.add(item)
    db.commit()
    return item


@pantry_router.patch("/{item_id}", response_model=PantryOut)
def patch_pantry(item_id: uuid.UUID, body: PantryPatch, user: CurrentUser, db: DbSession) -> PantryItem:
    item = _pantry_item(db, user.id, item_id)
    changes = body.model_dump(exclude_unset=True)
    if "name" in changes:
        name = (changes["name"] or "").strip()
        if not name:
            raise ValidationFailed("name cannot be empty")
        if "food_id" not in changes and name.lower() != item.name.lower():
            # A renamed item must not stay linked to the old food.
            food = lookup_by_name(db, name)
            changes["food_id"] = food.id if food else None
        changes["name"] = name
    elif changes.get("food_id"):
        changes["name"] = get_food(db, changes["food_id"]).name
    if changes.get("food_id"):
        get_food(db, changes["food_id"])
    for key, value in changes.items():
        setattr(item, key, value)
    db.commit()
    return item


@pantry_router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_pantry(item_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    db.delete(_pantry_item(db, user.id, item_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ grocery lists


def _grocery_item(db: Session, user_id: uuid.UUID, list_id: uuid.UUID, item_id: uuid.UUID) -> GroceryItem:
    item = db.scalar(
        select(GroceryItem)
        .join(GroceryList, GroceryList.id == GroceryItem.list_id)
        .where(GroceryItem.id == item_id, GroceryList.id == list_id, GroceryList.user_id == user_id)
    )
    if item is None:
        raise NotFound("Grocery item not found")
    return item


@grocery_router.get("", response_model=list[GroceryListOut])
def list_grocery(user: CurrentUser, db: DbSession) -> list[GroceryList]:
    stmt = select(GroceryList).where(GroceryList.user_id == user.id).order_by(GroceryList.created_at.desc())
    return list(db.scalars(stmt))


@grocery_router.post("", response_model=GroceryListOut, status_code=status.HTTP_201_CREATED)
def create_grocery(body: GroceryListIn, user: CurrentUser, db: DbSession) -> GroceryList:
    grocery = GroceryList(
        user_id=user.id, title=body.title, items=[GroceryItem(**i.model_dump()) for i in body.items]
    )
    db.add(grocery)
    db.commit()
    return grocery


@grocery_router.post("/from-recipe/{recipe_id}", response_model=GroceryListOut, status_code=status.HTTP_201_CREATED)
def grocery_from_recipe(
    recipe_id: uuid.UUID, user: CurrentUser, db: DbSession, body: FromRecipeIn | None = None
) -> GroceryList:
    detail = recipes.recipe_detail(db, user, recipe_id, body.servings if body else None)
    grocery = GroceryList(
        user_id=user.id,
        title=f"{detail.title} ({detail.servings:g} servings)"[:200],
        items=[GroceryItem(food_id=i.food_id, name=i.name, quantity=i.grams, unit="g") for i in detail.ingredients],
    )
    db.add(grocery)
    db.commit()
    return grocery


@grocery_router.patch("/{list_id}/items/{item_id}", response_model=GroceryItemOut)
def patch_grocery_item(
    list_id: uuid.UUID, item_id: uuid.UUID, body: GroceryItemPatch, user: CurrentUser, db: DbSession
) -> GroceryItem:
    item = _grocery_item(db, user.id, list_id, item_id)
    for key, value in body.model_dump(exclude_unset=True).items():
        if value is None and key in ("name", "checked"):
            raise ValidationFailed(f"{key} cannot be null")
        setattr(item, key, value)
    db.commit()
    return item


@grocery_router.delete("/{list_id}/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_grocery_item(list_id: uuid.UUID, item_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    db.delete(_grocery_item(db, user.id, list_id, item_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ meal plans


@plans_router.get("", response_model=list[MealPlanOut])
def list_plans(user: CurrentUser, db: DbSession, week_start: date | None = None) -> list[MealPlanOut]:
    return [meal_plans.to_out(p) for p in meal_plans.list_plans(db, user, week_start)]


@plans_router.post("", response_model=MealPlanOut, status_code=status.HTTP_201_CREATED)
def generate_plan(body: MealPlanIn, user: CurrentUser, db: DbSession) -> MealPlanOut:
    return meal_plans.to_out(meal_plans.generate(db, user, body.week_start))

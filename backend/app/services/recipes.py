"""Recipe queries, scaling and calculated nutrition."""

from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFound, ValidationFailed
from app.models.food import Food
from app.models.logs import FoodLog
from app.models.recipe import PantryItem, Recipe
from app.models.user import User
from app.schemas.common import Nutrients, NutrientsIn
from app.schemas.food import FoodLogCreate
from app.schemas.kitchen import RecipeDetail, RecipeIngredientOut, RecipeLogIn, RecipeSummary
from app.services.diet import diet_allows
from app.services.foods import ingredient_names, per_100g
from app.services.ledger.logs import create_log
from app.services.nutrition.conversion import NUTRIENT_KEYS
from app.services.profile import ensure_profile, local_today
from app.services.safety.engine import SafetyContext, SafetyItem, build_context, evaluate

DATA_SOURCE = "calculated_from_ingredients"


def recipe_foods(db: Session, recipe: Recipe) -> dict[uuid.UUID, Food]:
    ids = {i.food_id for i in recipe.ingredients}
    return {f.id: f for f in db.scalars(select(Food).where(Food.id.in_(ids)))}


def nutrition_per_serving(recipe: Recipe, foods: dict[uuid.UUID, Food]) -> tuple[dict[str, float | None], str]:
    """Sum of ingredients / servings. One unknown ingredient value makes that nutrient unknown."""
    totals: dict[str, float | None] = dict.fromkeys(NUTRIENT_KEYS, 0.0)
    for ing in recipe.ingredients:
        values = per_100g(foods[ing.food_id])
        for key in NUTRIENT_KEYS:
            value, total = values[key], totals[key]
            totals[key] = None if value is None or total is None else total + value * ing.grams / 100.0
    if not recipe.ingredients:
        totals = dict.fromkeys(NUTRIENT_KEYS)
    out = {k: None if v is None else round(v / recipe.servings, 1) for k, v in totals.items()}
    levels = {foods[i.food_id].confidence for i in recipe.ingredients}
    if out["kcal"] is None or "unknown" in levels:
        return out, "unknown"
    return out, "estimated" if "estimated" in levels else "calculated"


def safety_item(recipe: Recipe, foods: dict[uuid.UUID, Food]) -> SafetyItem:
    allergens: dict[str, str] = {}
    names: list[str] = []
    for food in foods.values():
        names.extend([food.name, *ingredient_names(food)])
        for a in food.allergens:
            if allergens.get(a.allergen_code) != "contains":
                allergens[a.allergen_code] = a.presence
    declared = bool(foods) and all(f.allergen_status == "declared" for f in foods.values())
    return SafetyItem(
        name=recipe.title,
        diet_type=recipe.diet_type,
        allergens=sorted(allergens.items()),
        allergen_status="declared" if declared else "unknown",
        ingredient_names=names,
    )


class Pantry:
    """The user's unexpired pantry, matched by catalogue food or by name."""

    def __init__(self, db: Session, user: User) -> None:
        today = local_today(ensure_profile(db, user))
        rows = [
            p
            for p in db.scalars(select(PantryItem).where(PantryItem.user_id == user.id))
            if (p.expires_on is None or p.expires_on >= today) and p.quantity != 0
        ]
        self._ids = {p.food_id for p in rows if p.food_id}
        self._names = {p.name.strip().lower() for p in rows}

    def has(self, food: Food) -> bool:
        return food.id in self._ids or food.name.lower() in self._names


def _visible(user: User):  # type: ignore[no-untyped-def]
    return or_(Recipe.is_public.is_(True), Recipe.owner_user_id == user.id)


def visible_recipes(db: Session, user: User) -> list[Recipe]:
    return list(db.scalars(select(Recipe).where(_visible(user)).order_by(Recipe.title)))


def get_recipe(db: Session, user: User, recipe_id: uuid.UUID) -> Recipe:
    recipe = db.scalar(select(Recipe).where(Recipe.id == recipe_id, _visible(user)))
    if recipe is None:
        raise NotFound("Recipe not found")
    return recipe


def _summary(recipe: Recipe, foods: dict[uuid.UUID, Food], pantry: Pantry, ctx: SafetyContext) -> RecipeSummary:
    nutrients, confidence = nutrition_per_serving(recipe, foods)
    safety = evaluate(safety_item(recipe, foods), ctx)
    matched = sum(pantry.has(foods[i.food_id]) for i in recipe.ingredients)
    return RecipeSummary(
        id=recipe.id,
        title=recipe.title,
        cuisine=recipe.cuisine,
        diet_type=recipe.diet_type,
        servings=recipe.servings,
        prep_minutes=recipe.prep_minutes,
        cook_minutes=recipe.cook_minutes,
        total_minutes=recipe.prep_minutes + recipe.cook_minutes,
        meal_periods=recipe.meal_periods,
        nutrients_per_serving=Nutrients(**nutrients),
        confidence=confidence,  # type: ignore[arg-type]
        data_source=DATA_SOURCE,
        pantry_match=round(matched / len(recipe.ingredients), 2) if recipe.ingredients else 0.0,
        safety_verdict=safety.verdict,
        safety_notes=safety.reasons + safety.warnings,
    )


def list_recipes(
    db: Session, user: User, *, q: str | None, diet_type: str | None, max_minutes: int | None, use_pantry: bool
) -> list[RecipeSummary]:
    stmt = select(Recipe).where(_visible(user)).order_by(Recipe.title)
    if q and q.strip():
        stmt = stmt.where(func.lower(Recipe.title).contains(q.strip().lower(), autoescape=True))
    if max_minutes is not None:
        stmt = stmt.where(Recipe.prep_minutes + Recipe.cook_minutes <= max_minutes)
    pantry, ctx = Pantry(db, user), build_context(db, user)
    out: list[RecipeSummary] = []
    for recipe in db.scalars(stmt):
        foods = recipe_foods(db, recipe)
        if diet_type and not diet_allows(diet_type, recipe.diet_type, safety_item(recipe, foods).ingredient_names):
            continue
        summary = _summary(recipe, foods, pantry, ctx)
        if use_pantry and summary.pantry_match == 0:
            continue
        out.append(summary)
    if use_pantry:
        out.sort(key=lambda r: (-r.pantry_match, r.title))
    return out


def log_servings(db: Session, user: User, recipe: Recipe, data: RecipeLogIn) -> FoodLog:
    if not recipe.ingredients:
        raise ValidationFailed("This recipe has no ingredients to calculate from")
    per_serving, confidence = nutrition_per_serving(recipe, recipe_foods(db, recipe))
    scaled = {k: None if v is None else round(v * data.servings, 1) for k, v in per_serving.items()}
    return create_log(
        db,
        user,
        FoodLogCreate(
            custom_name=recipe.title[:200],
            custom_nutrients=NutrientsIn(**scaled),
            quantity=data.servings,
            unit="piece",  # one piece is one serving
            meal_period=data.meal_period,
        ),
        source="recipe",
        extra={
            "data_source": DATA_SOURCE,
            "confidence": confidence,
            "recipe_id": str(recipe.id),
            "serving": {"unit": "piece", "label": "serving"},
        },
    )


def recipe_detail(db: Session, user: User, recipe_id: uuid.UUID, servings: float | None) -> RecipeDetail:
    recipe = get_recipe(db, user, recipe_id)
    foods, pantry = recipe_foods(db, recipe), Pantry(db, user)
    wanted = servings or recipe.servings
    summary = _summary(recipe, foods, pantry, build_context(db, user)).model_dump()
    return RecipeDetail(
        **{**summary, "servings": wanted},
        base_servings=recipe.servings,
        equipment=recipe.equipment,
        steps=recipe.steps,
        ingredients=[
            RecipeIngredientOut(
                food_id=i.food_id,
                name=foods[i.food_id].name,
                grams=round(i.grams * wanted / recipe.servings, 1),
                note=i.note,
                in_pantry=pantry.has(foods[i.food_id]),
            )
            for i in recipe.ingredients
        ],
    )

"""Food catalogue queries and serialisation."""

from __future__ import annotations

import re
import uuid
from collections.abc import Sequence

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFound
from app.models.food import Food, FoodAlias
from app.schemas.common import Nutrients
from app.schemas.food import AllergenOut, FoodDetail, FoodSummary, IngredientOut, ServingOut
from app.services.diet import diet_allows, sql_diet_candidates
from app.services.parser import singularise
from app.services.nutrition.conversion import PER_100G_FIELDS, ServingOption


def per_100g(food: Food) -> dict[str, float | None]:
    return {key: getattr(food, attr) for key, attr in PER_100G_FIELDS.items()}


def serving_options(food: Food) -> list[ServingOption]:
    ordered = sorted(food.servings, key=lambda s: (not s.is_default, s.grams))
    return [ServingOption(s.unit, s.label, s.grams) for s in ordered]


def default_serving(food: Food) -> ServingOut | None:
    options = serving_options(food)
    return ServingOut(unit=options[0].unit, label=options[0].label, grams=options[0].grams) if options else None


def ingredient_names(food: Food) -> list[str]:
    return [i.ingredient_name for i in food.ingredients]


def to_summary(food: Food) -> FoodSummary:
    return FoodSummary(
        id=food.id,
        name=food.name,
        category=food.category,
        cuisine=food.cuisine,
        diet_type=food.diet_type,
        state=food.state,
        per_100g=Nutrients(**per_100g(food)),
        confidence=food.confidence,  # type: ignore[arg-type]
        data_source=food.data_source,
        default_serving=default_serving(food),
    )


def to_detail(food: Food) -> FoodDetail:
    return FoodDetail(
        **to_summary(food).model_dump(),
        servings=[ServingOut(unit=o.unit, label=o.label, grams=o.grams) for o in serving_options(food)],
        aliases=sorted(a.alias for a in food.aliases),
        allergens=[AllergenOut(allergen_code=a.allergen_code, presence=a.presence) for a in food.allergens],  # type: ignore[arg-type]
        allergen_status=food.allergen_status,  # type: ignore[arg-type]
        ingredients=[
            IngredientOut(ingredient_name=i.ingredient_name, ingredient_food_id=i.ingredient_food_id, grams=i.grams)
            for i in food.ingredients
        ],
        sodium_mg_100g=food.sodium_mg_100g,
        sugar_100g=food.sugar_100g,
        source_ref=food.source_ref,
        verified_at=food.verified_at,
    )


def get_food(db: Session, food_id: uuid.UUID, *, active_only: bool = True) -> Food:
    food = db.get(Food, food_id)
    if food is None or (active_only and not food.is_active):
        raise NotFound("Food not found")
    return food


def search_foods(
    db: Session,
    *,
    q: str | None = None,
    diet_type: str | None = None,
    category: str | None = None,
    categories: Sequence[str] | None = None,
) -> list[Food]:
    """All matching active foods (name or alias), best name matches first."""
    stmt = select(Food).where(Food.is_active.is_(True))
    order = [Food.name]
    if q and q.strip():
        term = q.strip().lower()
        alias_match = select(FoodAlias.food_id).where(func.lower(FoodAlias.alias).contains(term, autoescape=True))
        stmt = stmt.where(or_(func.lower(Food.name).contains(term, autoescape=True), Food.id.in_(alias_match)))
        exact_alias = select(FoodAlias.food_id).where(func.lower(FoodAlias.alias) == term)
        rank = case(
            (func.lower(Food.name) == term, 0),
            (Food.id.in_(exact_alias), 1),
            (func.lower(Food.name).startswith(term, autoescape=True), 2),
            else_=3,
        )
        order = [rank, Food.name]
    if category:
        stmt = stmt.where(Food.category == category)
    if categories:
        stmt = stmt.where(Food.category.in_(list(categories)))
    candidates = sql_diet_candidates(diet_type)
    if candidates is not None:
        stmt = stmt.where(Food.diet_type.in_(sorted(candidates)))
    foods = list(db.scalars(stmt.order_by(*order)))
    if diet_type == "jain":
        foods = [f for f in foods if diet_allows("jain", f.diet_type, ingredient_names(f))]
    return foods


def lookup_by_name(db: Session, text: str) -> Food | None:
    """Exact (case-insensitive) match on name or alias."""
    term = text.strip().lower()
    food = db.scalar(select(Food).where(Food.is_active.is_(True), func.lower(Food.name) == term))
    if food is not None:
        return food
    return db.scalar(
        select(Food)
        .join(FoodAlias, FoodAlias.food_id == Food.id)
        .where(Food.is_active.is_(True), func.lower(FoodAlias.alias) == term)
        .limit(1)
    )


def find_by_words(db: Session, text: str) -> Food | None:
    """Same words in another order: 'white rice' finds 'Rice, cooked (white)'.

    Every word must be in one name. Eaten foods come before raw ingredients, then the shortest name.
    """
    need = {singularise(w) for w in re.findall(r"[a-z]+", text.lower())}
    if not need:
        return None
    best: tuple[tuple[bool, int, str], Food] | None = None
    for food in db.scalars(select(Food).where(Food.is_active.is_(True))):
        for name in (food.name, *(a.alias for a in food.aliases)):
            have = {singularise(w) for w in re.findall(r"[a-z]+", name.lower())}
            if need <= have:
                score = (food.category == "ingredient", len(have), food.name)
                if best is None or score < best[0]:
                    best = (score, food)
    return best[1] if best else None


def _edit_distance(a: str, b: str) -> int:
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        new = [i]
        for j, cb in enumerate(b, 1):
            new.append(min(row[j] + 1, new[-1] + 1, row[j - 1] + (ca != cb)))
        row = new
    return row[-1]


def _spelling_cost(word: str, options: set[str]) -> int | None:
    """0 when exact; small edits allowed for longer words with the same first letter."""
    if word in options:
        return 0
    allowed = 0 if len(word) < 4 else 1 if len(word) < 6 else 2
    costs = [c for o in options if o[0] == word[0] and len(o) >= 4 and (c := _edit_distance(word, o)) <= allowed]
    return min(costs) if costs else None


def find_by_spelling(db: Session, text: str) -> Food | None:
    """'chikken fry' finds 'Chicken fry'. For drafts only: the person must check the result."""
    words = [singularise(w) for w in re.findall(r"[a-z]+", text.lower())]
    if not words:
        return None
    best: tuple[tuple[int, bool, int, str], Food] | None = None
    for food in db.scalars(select(Food).where(Food.is_active.is_(True))):
        for name in (food.name, *(a.alias for a in food.aliases)):
            have = {singularise(w) for w in re.findall(r"[a-z]+", name.lower())}
            costs = [_spelling_cost(w, have) for w in words]
            if None in costs:
                continue
            score = (sum(c for c in costs if c), food.category == "ingredient", len(have), food.name)
            if best is None or score < best[0]:
                best = (score, food)
    return best[1] if best else None

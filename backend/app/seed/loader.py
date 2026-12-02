"""Idempotent seed loaders (upsert by slug / natural key)."""

from __future__ import annotations

import re

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.food import AllergenSynonym, Food, FoodAlias, FoodAllergen, FoodIngredient, FoodServing
from app.models.recipe import Recipe, RecipeIngredient
from app.seed.catalogue import ALLERGEN_SYNONYMS, DATA_SOURCE, FOODS, SOURCE_REF, SeedFood
from app.seed.recipes import RECIPES


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _apply(food: Food, seed: SeedFood) -> None:
    kcal, protein, carbs, fat, fibre = seed.n
    food.name = seed.name
    food.category = seed.category
    food.cuisine = seed.cuisine
    food.diet_type = seed.diet_type
    food.state = seed.state
    food.kcal_100g, food.protein_100g, food.carbs_100g, food.fat_100g, food.fibre_100g = kcal, protein, carbs, fat, fibre
    food.sodium_mg_100g = seed.sodium
    food.sugar_100g = seed.sugar
    food.data_source = DATA_SOURCE
    food.source_ref = SOURCE_REF
    food.confidence = "estimated"
    food.allergen_status = seed.allergen_status
    food.verified_at = None
    food.is_active = True


def seed_foods(db: Session) -> int:
    count = 0
    for seed in FOODS:
        slug = slugify(seed.name)
        food = db.scalar(select(Food).where(Food.slug == slug))
        if food is None:
            food = Food(slug=slug)
            db.add(food)
        _apply(food, seed)
        db.flush()
        for model in (FoodAlias, FoodServing, FoodAllergen, FoodIngredient):
            db.execute(delete(model).where(model.food_id == food.id))
        db.expire(food, ["aliases", "servings", "allergens", "ingredients"])
        for alias in seed.aliases:
            db.add(FoodAlias(food_id=food.id, alias=alias, language=None, region="IN"))
        for i, (unit, label, grams) in enumerate(seed.servings):
            db.add(FoodServing(food_id=food.id, unit=unit, label=label, grams=grams, is_default=i == 0))
        for code, presence in seed.allergens.items():
            db.add(FoodAllergen(food_id=food.id, allergen_code=code, presence=presence))
        for name in seed.ingredients:
            db.add(FoodIngredient(food_id=food.id, ingredient_name=name, grams=None))
        count += 1
    db.flush()
    return count


def seed_allergen_synonyms(db: Session) -> int:
    existing = {(s.allergen_code, s.term) for s in db.scalars(select(AllergenSynonym))}
    added = 0
    for code, terms in ALLERGEN_SYNONYMS.items():
        for term in terms:
            if (code, term) not in existing:
                db.add(AllergenSynonym(allergen_code=code, term=term))
                added += 1
    db.flush()
    return added


def seed_recipes(db: Session) -> int:
    for seed in RECIPES:
        slug = slugify(seed.title)
        recipe = db.scalar(select(Recipe).where(Recipe.slug == slug))
        if recipe is None:
            recipe = Recipe(slug=slug)
            db.add(recipe)
        recipe.title = seed.title
        recipe.cuisine = seed.cuisine
        recipe.diet_type = seed.diet_type
        recipe.servings = seed.servings
        recipe.prep_minutes = seed.prep
        recipe.cook_minutes = seed.cook
        recipe.meal_periods = list(seed.meal_periods)
        recipe.equipment = list(seed.equipment)
        recipe.steps = list(seed.steps)
        recipe.is_public = True
        recipe.owner_user_id = None
        db.flush()
        db.execute(delete(RecipeIngredient).where(RecipeIngredient.recipe_id == recipe.id))
        db.expire(recipe, ["ingredients"])
        for food_slug, grams in seed.ingredients:
            food = db.scalars(select(Food).where(Food.slug == food_slug)).one()
            db.add(RecipeIngredient(recipe_id=recipe.id, food_id=food.id, grams=grams))
    db.flush()
    return len(RECIPES)


def seed_all(db: Session) -> dict[str, int]:
    result = {
        "foods": seed_foods(db),
        "allergen_synonyms": seed_allergen_synonyms(db),
        "recipes": seed_recipes(db),
    }
    db.commit()
    return result

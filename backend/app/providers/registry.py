"""Provider registry and catalogue matching for menu items."""

from __future__ import annotations

from dataclasses import replace
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFound, ProviderUnavailable
from app.models.food import Food
from app.providers.base import FoodProvider, MenuItem, Quote, clean_text, require
from app.providers.mock_swiggy import MockSwiggyProvider
from app.providers.swiggy_mcp import SwiggyMCPProvider
from app.services.foods import per_100g
from app.services.nutrition.conversion import scale_per_100g
from app.services.safety.engine import SafetyItem


@lru_cache
def _providers() -> dict[str, FoodProvider]:
    providers: list[FoodProvider] = [MockSwiggyProvider(), SwiggyMCPProvider()]
    return {p.provider: p for p in providers}


def all_providers() -> list[FoodProvider]:
    return list(_providers().values())


def get_food_provider(name: str) -> FoodProvider:
    provider = _providers().get(name)
    if provider is None:
        raise NotFound("Unknown provider", {"provider": name})
    return provider


def _clean(item: MenuItem) -> MenuItem:
    return replace(
        item,
        name=clean_text(item.name),
        restaurant=clean_text(item.restaurant),
        description=clean_text(item.description, 500),
    )


def usable_provider(name: str) -> FoodProvider:
    """Known and enabled, else NOT_FOUND / PROVIDER_UNAVAILABLE."""
    provider = get_food_provider(name)
    if not provider.enabled:
        raise ProviderUnavailable(f"{provider.display_name} is not enabled", {"provider": provider.provider})
    return provider


def search_menu(provider: FoodProvider, q: str | None, meal_period: str | None) -> list[MenuItem]:
    require(provider, "food_search")
    return [_clean(i) for i in provider.search(q, meal_period)]


def get_quote(provider: FoodProvider, items: list[tuple[str, int]]) -> Quote:
    require(provider, "pricing")
    require(provider, "cart")
    quote = provider.quote(items)
    return replace(quote, lines=[replace(line, item=_clean(line.item)) for line in quote.lines])


def matched_food(db: Session, item: MenuItem) -> Food | None:
    if not item.food_slug:
        return None
    return db.scalar(select(Food).where(Food.slug == item.food_slug, Food.is_active.is_(True)))


def item_nutrients(food: Food | None, item: MenuItem) -> dict[str, float | None]:
    if food is None or item.portion_grams is None:
        return dict.fromkeys(("kcal", "protein_g", "carbs_g", "fat_g", "fibre_g"))
    return scale_per_100g(per_100g(food), item.portion_grams)


def item_safety(food: Food | None, item: MenuItem) -> SafetyItem:
    """Restaurant items: allergens from the matched catalogue dish, but declaration
    status stays 'unknown' because restaurant recipes vary."""
    if food is None:
        return SafetyItem(name=item.name, diet_type=None, allergen_status="unknown", is_provider_item=True)
    return SafetyItem(
        name=item.name,
        diet_type=food.diet_type,
        allergens=[(a.allergen_code, a.presence) for a in food.allergens],
        allergen_status="unknown",
        ingredient_names=[i.ingredient_name for i in food.ingredients],
        is_provider_item=True,
        food_id=food.id,
    )

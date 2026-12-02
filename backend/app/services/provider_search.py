"""Menu search: untrusted provider items + safety check + estimated nutrition."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.user import User
from app.providers.registry import item_nutrients, item_safety, matched_food, search_menu, usable_provider
from app.schemas.common import Nutrients
from app.schemas.order import ProviderMenuItem, ProviderSearchOut
from app.services.safety.engine import build_context, evaluate


def search(db: Session, user: User, provider_name: str, q: str | None, meal_period: str | None) -> ProviderSearchOut:
    provider = usable_provider(provider_name)
    ctx = build_context(db, user)
    items: list[ProviderMenuItem] = []
    excluded = 0
    for item in search_menu(provider, q, meal_period):
        food = matched_food(db, item)
        safety = evaluate(item_safety(food, item), ctx)
        if safety.excluded:
            excluded += 1
            continue
        nutrients = item_nutrients(food, item)
        items.append(
            ProviderMenuItem(
                external_item_id=item.external_item_id,
                name=item.name,
                restaurant=item.restaurant,
                price_inr=item.price_inr,
                price_label=provider.price_label,
                availability=item.availability,  # type: ignore[arg-type]
                is_mock=provider.is_mock,
                food_id=food.id if food else None,
                serving={"label": "1 portion (estimated)", "grams": item.portion_grams},
                nutrients=Nutrients(**nutrients),
                confidence="estimated" if nutrients["kcal"] is not None else "unknown",
                data_source=f"{provider.provider}:catalogue_match" if food else provider.provider,
                warnings=safety.warnings,
            )
        )
    return ProviderSearchOut(
        provider=provider.provider,
        is_mock=provider.is_mock,
        meal_period=meal_period,  # type: ignore[arg-type]
        items=items,
        excluded_count=excluded,
    )

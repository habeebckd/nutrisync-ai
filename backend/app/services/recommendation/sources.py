"""Extra candidate sources beyond the food catalogue."""

from __future__ import annotations

from app.providers.registry import all_providers, item_nutrients, item_safety, matched_food, search_menu
from app.services.recommendation.engine import Candidate, SourceContext, register_source


@register_source("order")
def provider_candidates(ctx: SourceContext) -> list[Candidate]:
    candidates: list[Candidate] = []
    for provider in all_providers():
        if not (provider.enabled and provider.capabilities.food_search):
            continue
        for item in search_menu(provider, None, ctx.meal_period):
            if item.availability == "unavailable":
                continue
            food = matched_food(ctx.db, item)
            nutrients = item_nutrients(food, item)
            candidates.append(
                Candidate(
                    key=f"food:{food.id}" if food else f"{provider.provider}:{item.external_item_id}",
                    name=item.name,
                    mode="order",
                    nutrients=nutrients,
                    confidence="estimated" if nutrients["kcal"] is not None else "unknown",
                    data_source=f"{provider.provider}:catalogue_match" if food else provider.provider,
                    safety_item=item_safety(food, item),
                    serving_label="1 portion (estimated)",
                    serving_grams=item.portion_grams,
                    food_id=food.id if food else None,
                    cuisine=food.cuisine if food else None,
                    price_inr=item.price_inr,
                    provider=provider.provider,
                    availability=item.availability,
                    is_mock=provider.is_mock,
                    external_item_id=item.external_item_id,
                    extra_warnings=[provider.price_label] if provider.is_mock else [],
                )
            )
    return candidates

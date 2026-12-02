from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.providers.registry import all_providers
from app.schemas.common import MealPeriod
from app.schemas.order import ProviderOut, ProviderSearchOut
from app.services import provider_search

router = APIRouter(prefix="/providers", tags=["providers"])


@router.get("", response_model=list[ProviderOut])
def list_providers(_: CurrentUser) -> list[ProviderOut]:
    return [
        ProviderOut(
            provider=p.provider,
            display_name=p.display_name,
            enabled=p.enabled,
            is_mock=p.is_mock,
            capabilities=p.capabilities.as_dict(),
            connected=p.enabled and p.is_mock,  # the demo provider needs no account link
        )
        for p in all_providers()
    ]


@router.get("/{provider}/search", response_model=ProviderSearchOut)
def search(
    provider: str,
    user: CurrentUser,
    db: DbSession,
    q: Annotated[str | None, Query(max_length=100)] = None,
    meal_period: MealPeriod | None = None,
) -> ProviderSearchOut:
    return provider_search.search(db, user, provider, q, meal_period)

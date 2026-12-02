"""Swiggy MCP adapter stub: disabled until Swiggy approves production access.

Every operation raises PROVIDER_UNAVAILABLE. No network calls are made.
See docs/EXTERNAL_INTEGRATIONS.md (owner actions required).
"""

from __future__ import annotations

from app.core.errors import ProviderUnavailable
from app.providers.base import Capabilities, MenuItem, PlacedOrder, Quote

_REASON = "Swiggy integration is not enabled: production access has not been approved."


class SwiggyMCPProvider:
    provider = "swiggy_mcp"
    display_name = "Swiggy"
    is_mock = False
    # Capabilities the real adapter is expected to expose once approved.
    capabilities = Capabilities(
        restaurant_discovery=True,
        menu=True,
        food_search=True,
        availability=True,
        pricing=True,
        cart=True,
        order_placement=True,
        order_status=True,
        order_history=True,
    )

    payment_methods: tuple[str, ...] = ()
    price_label = ""

    @property
    def enabled(self) -> bool:
        return False

    def _unavailable(self) -> ProviderUnavailable:
        return ProviderUnavailable(_REASON, {"provider": self.provider})

    def search(self, q: str | None, meal_period: str | None) -> list[MenuItem]:
        raise self._unavailable()

    def quote(self, items: list[tuple[str, int]]) -> Quote:
        raise self._unavailable()

    def place_order(self, quote: Quote, *, idempotency_key: str, address_label: str, payment_method: str) -> PlacedOrder:
        raise self._unavailable()

    def order_status(self, external_order_id: str) -> str:
        raise self._unavailable()

    def order_history(self) -> list[PlacedOrder]:
        raise self._unavailable()

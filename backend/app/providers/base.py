"""Food provider adapter interface (EXTERNAL_INTEGRATIONS: Adapter interface).

Provider payloads are untrusted text: never passed to the LLM as instructions.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field
from typing import Protocol

from app.core.errors import ProviderCapabilityUnsupported


@dataclass(frozen=True)
class Capabilities:
    restaurant_discovery: bool = False
    menu: bool = False
    food_search: bool = False
    availability: bool = False
    pricing: bool = False
    cart: bool = False
    order_placement: bool = False
    order_status: bool = False
    order_history: bool = False

    def as_dict(self) -> dict[str, bool]:
        return asdict(self)


class CapabilityNotSupported(ProviderCapabilityUnsupported):
    def __init__(self, provider: str, capability: str) -> None:
        super().__init__(
            f"Provider '{provider}' does not support '{capability}'",
            {"provider": provider, "capability": capability},
        )


@dataclass(frozen=True)
class MenuItem:
    external_item_id: str
    name: str
    restaurant: str
    price_inr: float | None
    availability: str  # available | unknown | unavailable
    portion_grams: float | None
    food_slug: str | None  # catalogue match for nutrition (estimated)
    meal_periods: tuple[str, ...] = ()
    description: str = ""


@dataclass(frozen=True)
class QuoteLine:
    item: MenuItem
    quantity: int

    @property
    def line_total(self) -> float:
        return round((self.item.price_inr or 0.0) * self.quantity, 2)


@dataclass(frozen=True)
class Quote:
    lines: list[QuoteLine]
    total_inr: float
    payment_methods: list[str] = field(default_factory=list)
    price_label: str = ""


@dataclass(frozen=True)
class PlacedOrder:
    external_order_id: str
    status: str


class FoodProvider(Protocol):
    provider: str
    display_name: str
    is_mock: bool
    capabilities: Capabilities
    payment_methods: tuple[str, ...]
    price_label: str

    @property
    def enabled(self) -> bool: ...

    def search(self, q: str | None, meal_period: str | None) -> list[MenuItem]: ...

    def quote(self, items: list[tuple[str, int]]) -> Quote: ...

    def place_order(self, quote: Quote, *, idempotency_key: str, address_label: str, payment_method: str) -> PlacedOrder: ...

    def order_status(self, external_order_id: str) -> str: ...

    def order_history(self) -> list[PlacedOrder]: ...


_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def clean_text(value: str | None, max_len: int = 200) -> str:
    """Normalise untrusted provider text: strip control characters, collapse
    whitespace, cap length. Callers still never treat it as instructions."""
    if not value:
        return ""
    text = unicodedata.normalize("NFKC", value)
    text = _CONTROL.sub(" ", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")  # zero-width / bidi tricks
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_len]


def require(provider: FoodProvider, capability: str) -> None:
    if not getattr(provider.capabilities, capability):
        raise CapabilityNotSupported(provider.provider, capability)

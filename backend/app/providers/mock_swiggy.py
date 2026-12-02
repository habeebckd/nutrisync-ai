"""Mock Swiggy adapter: static demo menu, demo prices, simulated orders.

Everything here is labelled `is_mock: true`; prices are demo values, not real.
No network calls are ever made.
"""

from __future__ import annotations

import hashlib

from app.core.errors import ValidationFailed
from app.providers.base import Capabilities, CapabilityNotSupported, MenuItem, PlacedOrder, Quote, QuoteLine

DEMO_PRICE_LABEL = "Demo price (mock provider, not a real Swiggy price)"
L, D, B, S = ("lunch",), ("dinner",), ("breakfast",), ("evening_snack",)

MENU: tuple[MenuItem, ...] = (
    MenuItem("demo-udupi-idli", "Idli (2 pcs) with sambar", "Demo Udupi Cafe", 60, "available", 80, "idli", B + S),
    MenuItem("demo-udupi-masala-dosa", "Masala dosa", "Demo Udupi Cafe", 90, "available", 200, "masala-dosa", B + L),
    MenuItem("demo-udupi-medu-vada", "Medu vada (2 pcs)", "Demo Udupi Cafe", 70, "available", 100, "medu-vada", B + S),
    MenuItem("demo-udupi-curd-rice", "Curd rice", "Demo Udupi Cafe", 110, "available", 250, "curd-rice", L + D),
    MenuItem("demo-dhaba-dal-tadka", "Dal tadka", "Demo Punjabi Dhaba", 160, "available", 250, "dal-tadka-toor", L + D),
    MenuItem("demo-dhaba-rajma", "Rajma masala", "Demo Punjabi Dhaba", 170, "available", 250, "rajma-curry", L + D),
    MenuItem("demo-dhaba-chole", "Chole", "Demo Punjabi Dhaba", 170, "available", 250, "chole-chana-masala", L + D),
    MenuItem("demo-dhaba-paneer-bm", "Paneer butter masala", "Demo Punjabi Dhaba", 240, "available", 250,
             "paneer-butter-masala", L + D),
    MenuItem("demo-dhaba-roti", "Tandoori roti", "Demo Punjabi Dhaba", 25, "available", 45, "roti-whole-wheat", L + D),
    MenuItem("demo-dhaba-naan", "Butter naan", "Demo Punjabi Dhaba", 55, "available", 90, "naan", L + D),
    MenuItem("demo-biryani-veg", "Veg biryani", "Demo Biryani House", 210, "available", 350, "veg-biryani", L + D),
    MenuItem("demo-biryani-chicken", "Chicken biryani", "Demo Biryani House", 280, "available", 400,
             "chicken-biryani", L + D),
    MenuItem("demo-snack-samosa", "Samosa (2 pcs)", "Demo Chaat Corner", 40, "available", 120, "samosa", S),
    MenuItem("demo-snack-dhokla", "Khaman dhokla", "Demo Chaat Corner", 80, "available", 150, "dhokla", S + B),
    MenuItem("demo-snack-sprouts", "Sprouts chaat", "Demo Chaat Corner", 90, "unknown", 150, "sprouts-salad", S + L),
)  # fmt: skip


class MockSwiggyProvider:
    provider = "mock_swiggy"
    display_name = "Swiggy (demo)"
    is_mock = True
    capabilities = Capabilities(
        restaurant_discovery=False,
        menu=True,
        food_search=True,
        availability=True,
        pricing=True,
        cart=True,
        order_placement=True,
        order_status=True,
        order_history=False,
    )
    payment_methods = ("cash_on_delivery",)
    price_label = DEMO_PRICE_LABEL

    def __init__(self) -> None:
        self._index = {item.external_item_id: item for item in MENU}
        self._placed: dict[str, str] = {}

    @property
    def enabled(self) -> bool:
        return True

    def search(self, q: str | None, meal_period: str | None) -> list[MenuItem]:
        items = list(MENU)
        if meal_period:
            items = [i for i in items if meal_period in i.meal_periods]
        if q and q.strip():
            term = q.strip().lower()
            items = [i for i in items if term in i.name.lower() or term in i.restaurant.lower()]
        return items

    def quote(self, items: list[tuple[str, int]]) -> Quote:
        lines: list[QuoteLine] = []
        for external_id, quantity in items:
            item = self._index.get(external_id)
            if item is None:
                raise ValidationFailed("Unknown menu item", {"external_item_id": external_id})
            if item.availability == "unavailable":
                raise ValidationFailed("Menu item is unavailable", {"external_item_id": external_id})
            if item.price_inr is None:
                raise ValidationFailed("Menu item has no price", {"external_item_id": external_id})
            lines.append(QuoteLine(item, quantity))
        total = round(sum(line.line_total for line in lines), 2)
        return Quote(lines=lines, total_inr=total, payment_methods=list(self.payment_methods), price_label=DEMO_PRICE_LABEL)

    def place_order(self, quote: Quote, *, idempotency_key: str, address_label: str, payment_method: str) -> PlacedOrder:
        if payment_method not in self.payment_methods:
            raise ValidationFailed("Unsupported payment method", {"supported": list(self.payment_methods)})
        external_id = "MOCK-" + hashlib.sha256(idempotency_key.encode()).hexdigest()[:12].upper()
        self._placed[external_id] = "placed"
        return PlacedOrder(external_order_id=external_id, status="placed")

    def order_status(self, external_order_id: str) -> str:
        # Demo behaviour: a mock order is reported delivered once it has been placed.
        return "delivered" if external_order_id.startswith("MOCK-") else "failed"

    def order_history(self) -> list[PlacedOrder]:
        raise CapabilityNotSupported(self.provider, "order_history")

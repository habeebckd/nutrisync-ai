"""Packaged-food lookup by barcode, using Open Food Facts at request time.

Only the barcode is sent. Results are community-entered, so they are "estimated"
at best and allergen data is always treated as unknown. Products are cached in
memory for a short time and never merged into our catalogue (ODbL).
"""

from __future__ import annotations

import logging
import math
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from app import __version__
from app.core.config import get_settings
from app.core.errors import NotFound, ProviderUnavailable, ValidationFailed
from app.core.rate_limit import limiter
from app.services.safety.engine import SafetyItem

logger = logging.getLogger(__name__)

API = "https://world.openfoodfacts.org/api/v2/product"
FIELDS = "product_name,brands,nutriments,allergens_tags,traces_tags,ingredients_text"
SOURCE = "open_food_facts"
ATTRIBUTION = "Data from Open Food Facts (openfoodfacts.org), under the Open Database License."
PER_MINUTE = 12  # below their 15 product reads per minute
CACHE_SECONDS = 3600
CACHE_SIZE = 500

# Our nutrient key -> (Open Food Facts key, largest possible value per 100 g)
NUTRIENTS = {
    "kcal": ("energy-kcal_100g", 900.0),
    "protein_g": ("proteins_100g", 100.0),
    "carbs_g": ("carbohydrates_100g", 100.0),
    "fat_g": ("fat_100g", 100.0),
    "fibre_g": ("fiber_100g", 100.0),
}
ALLERGEN_TAGS = {
    "en:milk": "milk", "en:eggs": "egg", "en:peanuts": "peanut", "en:nuts": "tree_nut",
    "en:soybeans": "soy", "en:gluten": "wheat_gluten", "en:fish": "fish", "en:crustaceans": "shellfish",
    "en:sesame-seeds": "sesame", "en:mustard": "mustard", "en:celery": "celery", "en:lupin": "lupin",
    "en:sulphur-dioxide-and-sulphites": "sulphite", "en:molluscs": "mollusc",
}  # fmt: skip


@dataclass(frozen=True)
class Product:
    barcode: str
    name: str
    brand: str | None
    per_100: dict[str, float | None]
    allergens: list[tuple[str, str]] = field(default_factory=list)
    ingredients: str = ""

    @property
    def confidence(self) -> str:
        return "unknown" if self.per_100["kcal"] is None else "estimated"

    def safety_item(self) -> SafetyItem:
        return SafetyItem(
            name=self.name,
            diet_type=None,
            allergens=self.allergens,
            allergen_status="unknown",
            ingredient_names=[self.ingredients] if self.ingredients else [],
        )


_cache: dict[str, tuple[float, Product | None]] = {}
_lock = threading.Lock()


def reset_cache() -> None:
    with _lock:
        _cache.clear()


def normalise(code: str) -> str:
    """Return the digits of a valid EAN-8, UPC-A, EAN-13 or GTIN-14 code."""
    digits = re.sub(r"[\s-]", "", code)
    if not re.fullmatch(r"[0-9]{8}|[0-9]{12,14}", digits):
        raise ValidationFailed("Enter the 8 to 14 digits printed under the barcode")
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(digits[:-1])))
    if (10 - total % 10) % 10 != int(digits[-1]):
        raise ValidationFailed("That barcode has a wrong digit; please check it")
    return digits


def _clean(value: Any, limit: int) -> str:
    text = value if isinstance(value, str) else ""
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())[:limit]


def _number(value: Any, maximum: float) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return round(number, 2) if math.isfinite(number) and 0 <= number <= maximum else None


def parse(barcode: str, raw: Any) -> Product | None:
    if not isinstance(raw, dict):
        return None
    name = _clean(raw.get("product_name"), 150)
    if not name:
        return None
    nutriments = raw.get("nutriments") if isinstance(raw.get("nutriments"), dict) else {}
    allergens: dict[str, str] = {}
    # "contains" is read last so it wins over "may contain".
    for key, presence in (("traces_tags", "may_contain"), ("allergens_tags", "contains")):
        tags = raw.get(key)
        for tag in tags if isinstance(tags, list) else []:
            code = ALLERGEN_TAGS.get(tag) if isinstance(tag, str) else None
            if code:
                allergens[code] = presence
    return Product(
        barcode=barcode,
        name=name,
        brand=_clean(raw.get("brands"), 100) or None,
        per_100={k: _number(nutriments.get(off), top) for k, (off, top) in NUTRIENTS.items()},
        allergens=sorted(allergens.items()),
        ingredients=_clean(raw.get("ingredients_text"), 5000),
    )


def _client() -> httpx.Client:
    return httpx.Client(timeout=8, headers={"User-Agent": f"NutriSyncAI/{__version__}"})


def _fetch(barcode: str) -> Product | None:
    try:
        with _client() as client:
            resp = client.get(f"{API}/{barcode}.json", params={"fields": FIELDS})
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        body = resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Barcode lookup failed (%s)", type(exc).__name__)
        raise ProviderUnavailable("Barcode lookup is not available right now") from None
    return parse(barcode, body.get("product")) if isinstance(body, dict) else None


def lookup(code: str) -> Product:
    barcode = normalise(code)
    if not get_settings().open_food_facts_enabled:
        raise ProviderUnavailable("Barcode lookup is turned off")
    now = time.monotonic()
    with _lock:
        hit = _cache.get(barcode)
    if hit is not None and now - hit[0] < CACHE_SECONDS:
        product = hit[1]
    else:
        if limiter.hit("open_food_facts", "all", PER_MINUTE) is not None:
            raise ProviderUnavailable("Barcode lookup is busy; try again in a minute")
        product = _fetch(barcode)
        with _lock:
            if len(_cache) >= CACHE_SIZE:
                _cache.pop(next(iter(_cache)))
            _cache[barcode] = (now, product)
    if product is None:
        raise NotFound("We could not find this product")
    return product

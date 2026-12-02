"""Serving conversion and nutrient scaling. Null means unknown, never zero."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

NUTRIENT_KEYS = ("kcal", "protein_g", "carbs_g", "fat_g", "fibre_g")
PER_100G_FIELDS = {
    "kcal": "kcal_100g",
    "protein_g": "protein_100g",
    "carbs_g": "carbs_100g",
    "fat_g": "fat_100g",
    "fibre_g": "fibre_100g",
}

Nutrients = dict[str, float | None]


class UnknownUnit(ValueError):
    def __init__(self, unit: str, available: list[str]) -> None:
        super().__init__(f"unit {unit!r} not available")
        self.unit = unit
        self.available = available


@dataclass(frozen=True)
class ServingOption:
    unit: str
    label: str
    grams: float


@dataclass(frozen=True)
class GramsResult:
    grams: float
    serving: ServingOption
    density_assumed: bool = False


def to_grams(quantity: float, unit: str, servings: Iterable[ServingOption]) -> GramsResult:
    """`grams = quantity x serving.grams`; `g` is grams, `ml` assumes density 1.0."""
    if unit == "g":
        return GramsResult(quantity, ServingOption("g", "gram", 1.0))
    if unit == "ml":
        return GramsResult(quantity, ServingOption("ml", "millilitre", 1.0), density_assumed=True)
    options = list(servings)
    for option in options:
        if option.unit == unit:
            return GramsResult(round(quantity * option.grams, 2), option)
    raise UnknownUnit(unit, sorted({"g", "ml", *(o.unit for o in options)}))


def scale_per_100g(per_100g: Mapping[str, float | None], grams: float, consumed_fraction: float = 1.0) -> Nutrients:
    """`nutrient = per_100g x grams / 100 x consumed_fraction`."""
    out: Nutrients = {}
    for key in NUTRIENT_KEYS:
        value = per_100g.get(key)
        out[key] = None if value is None else round(value * grams / 100.0 * consumed_fraction, 1)
    return out


def scale_nutrients(values: Mapping[str, float | None], factor: float) -> Nutrients:
    return {k: (None if values.get(k) is None else round(float(values[k]) * factor, 1)) for k in NUTRIENT_KEYS}  # type: ignore[arg-type]


def sum_nutrients(items: Iterable[Mapping[str, float | None]]) -> tuple[dict[str, float], int]:
    """Sum known values; returns (totals, number of items with any unknown nutrient)."""
    totals = dict.fromkeys(NUTRIENT_KEYS, 0.0)
    unknown_items = 0
    for item in items:
        has_unknown = False
        for key in NUTRIENT_KEYS:
            value = item.get(key)
            if value is None:
                has_unknown = True
            else:
                totals[key] += float(value)
        unknown_items += int(has_unknown)
    return {k: round(v, 1) for k, v in totals.items()}, unknown_items


def per_100g_from_ingredients(
    ingredients: Iterable[tuple[float | None, Mapping[str, float | None] | None]],
) -> Nutrients | None:
    """Composite food: weighted per-100 g from (grams, ingredient per-100 g) pairs.

    Any ingredient with unknown grams or values makes that nutrient unknown.
    Returns None when there are no ingredients with weights.
    """
    rows = list(ingredients)
    if not rows:
        return None
    total_grams = 0.0
    sums: dict[str, float | None] = dict.fromkeys(NUTRIENT_KEYS, 0.0)
    for grams, per_100g in rows:
        if grams is None or per_100g is None:
            return dict.fromkeys(NUTRIENT_KEYS, None)
        total_grams += grams
        for key in NUTRIENT_KEYS:
            value = per_100g.get(key)
            current = sums[key]
            sums[key] = None if value is None or current is None else current + value * grams / 100.0
    if total_grams <= 0:
        return None
    return {k: (None if v is None else round(v * 100.0 / total_grams, 1)) for k, v in sums.items()}

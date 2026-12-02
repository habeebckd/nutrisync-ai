"""Pure scoring functions (0..1 per factor, weighted to 0..100)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

MEAL_SHARES: dict[str, float] = {
    "breakfast": 0.25,
    "mid_morning": 0.10,
    "lunch": 0.30,
    "evening_snack": 0.10,
    "dinner": 0.25,
    "late_night": 0.05,
}
CONFIDENCE_SCORES = {"verified": 1.0, "calculated": 0.8, "estimated": 0.6, "unknown": 0.2}


def meal_budget(remaining: float, current_period: str, remaining_periods: list[str]) -> float:
    """Share of what is left today for the current period, weighted by typical meal shares."""
    periods = list(dict.fromkeys([current_period, *remaining_periods]))
    total = sum(MEAL_SHARES.get(p, 0.1) for p in periods)
    if total <= 0:
        return max(remaining, 0.0)
    return max(remaining, 0.0) * MEAL_SHARES.get(current_period, 0.1) / total


def nutrition_fit(
    kcal: float | None,
    protein_g: float | None,
    fibre_g: float | None,
    *,
    kcal_budget: float,
    protein_budget: float,
    fibre_budget: float,
) -> float:
    if kcal is None:
        return 0.0
    if kcal_budget <= 0:
        energy = 1.0 - min(kcal / 300.0, 1.0)  # target reached: lighter is better
    else:
        energy = 1.0 - min(abs(kcal - kcal_budget) / kcal_budget, 1.0)
    protein = min((protein_g or 0.0) / protein_budget, 1.0) if protein_budget > 0 else 0.5
    fibre = min((fibre_g or 0.0) / fibre_budget, 1.0) if fibre_budget > 0 else 0.5
    return 0.6 * energy + 0.25 * protein + 0.15 * fibre


def budget_fit(price: float | None, per_meal_budget: float | None) -> float:
    if price is None or per_meal_budget is None or per_meal_budget <= 0:
        return 0.5
    if price <= per_meal_budget:
        return 1.0
    return max(0.0, 1.0 - (price - per_meal_budget) / per_meal_budget)


def time_fit(mode: str, minutes: int | None, available_minutes: int | None, can_cook: bool | None) -> float:
    if mode == "log":
        return 0.8
    if mode == "order":
        return 0.7  # delivery time is never invented, so neutral-ish
    if can_cook is False:
        return 0.0
    if minutes is None or not available_minutes:
        return 0.5
    if minutes <= available_minutes:
        return 1.0
    return max(0.0, 1.0 - (minutes - available_minutes) / available_minutes)


def variety(times_recent: int) -> float:
    return max(0.0, 1.0 - 0.35 * times_recent)


@dataclass(frozen=True)
class FactorScores:
    nutrition_fit: float
    preference: float
    budget: float
    time_fit: float
    variety: float
    confidence: float

    def as_dict(self) -> dict[str, float]:
        return self.__dict__.copy()


def weighted_score(factors: FactorScores, weights: Mapping[str, float]) -> float:
    values = factors.as_dict()
    total_weight = sum(weights.values())
    score = sum(values[k] * w for k, w in weights.items()) / total_weight
    return round(score * 100, 1)

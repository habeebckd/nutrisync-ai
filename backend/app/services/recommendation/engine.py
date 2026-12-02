"""Recommendation pipeline: safety exclusions first, then deterministic ranking.

A score can never re-admit an excluded item: excluded candidates are dropped
before scoring and only counted.
"""

from __future__ import annotations

import uuid
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.logs import FoodLog
from app.models.profile import Profile
from app.models.user import User
from app.schemas.common import Nutrients
from app.schemas.recommendation import Recommendation, RecommendationResponse, RecoServing
from app.services.foods import default_serving, search_foods
from app.services.foods import per_100g as food_per_100g
from app.services.ledger.daily import build_ledger
from app.services.nutrition.conversion import scale_per_100g
from app.services.nutrition.supervision import SUPERVISION_NOTICE
from app.services.profile import ensure_profile
from app.services.recommendation import scoring
from app.services.safety.engine import SafetyContext, SafetyItem, build_context, evaluate

PERIOD_CATEGORIES: dict[str, tuple[str, ...]] = {
    "breakfast": ("breakfast", "bread", "beverage", "fruit", "dairy", "protein"),
    "mid_morning": ("fruit", "snack", "beverage", "dairy", "salad"),
    "lunch": ("rice", "dal", "curry", "bread", "vegetable", "main", "salad", "protein"),
    "evening_snack": ("snack", "beverage", "fruit", "salad", "sweet"),
    "dinner": ("rice", "dal", "curry", "bread", "vegetable", "main", "salad", "protein"),
    "late_night": ("dairy", "fruit", "beverage", "salad"),
}


@dataclass
class Candidate:
    key: str
    name: str
    mode: str  # log | cook | order
    nutrients: dict[str, float | None]
    confidence: str
    data_source: str
    safety_item: SafetyItem
    serving_label: str
    serving_grams: float | None
    food_id: uuid.UUID | None = None
    recipe_id: uuid.UUID | None = None
    cuisine: str | None = None
    price_inr: float | None = None
    provider: str | None = None
    availability: str = "unknown"
    is_mock: bool = False
    minutes: int | None = None
    external_item_id: str | None = None
    extra_warnings: list[str] = field(default_factory=list)


@dataclass
class SourceContext:
    db: Session
    user: User
    profile: Profile
    meal_period: str
    limit: int


CandidateSource = Callable[[SourceContext], list[Candidate]]
CANDIDATE_SOURCES: dict[str, CandidateSource] = {}


def register_source(mode: str) -> Callable[[CandidateSource], CandidateSource]:
    def decorator(fn: CandidateSource) -> CandidateSource:
        CANDIDATE_SOURCES[mode] = fn
        return fn

    return decorator


@register_source("log")
def catalogue_candidates(ctx: SourceContext) -> list[Candidate]:
    candidates: list[Candidate] = []
    for food in search_foods(ctx.db, categories=PERIOD_CATEGORIES.get(ctx.meal_period, ())):
        serving = default_serving(food)
        grams = serving.grams if serving else 100.0
        candidates.append(
            Candidate(
                key=f"food:{food.id}",
                name=food.name,
                mode="log",
                nutrients=scale_per_100g(food_per_100g(food), grams),
                confidence=food.confidence,
                data_source=food.data_source,
                safety_item=SafetyItem(
                    name=food.name,
                    diet_type=food.diet_type,
                    allergens=[(a.allergen_code, a.presence) for a in food.allergens],
                    allergen_status=food.allergen_status,
                    ingredient_names=[i.ingredient_name for i in food.ingredients],
                    food_id=food.id,
                ),
                serving_label=serving.label if serving else "100 g",
                serving_grams=grams,
                food_id=food.id,
                cuisine=food.cuisine,
                availability="available",
            )
        )
    return candidates


def _recent_counts(db: Session, user_id: uuid.UUID) -> Counter[str]:
    since = datetime.now(UTC) - timedelta(days=3)
    counts: Counter[str] = Counter()
    for food_id, name, snap in db.execute(
        select(FoodLog.food_id, FoodLog.custom_name, FoodLog.nutrition_snapshot).where(
            FoodLog.user_id == user_id, FoodLog.status == "confirmed", FoodLog.consumed_at >= since
        )
    ):
        if food_id:
            counts[f"food:{food_id}"] += 1
        label = (snap or {}).get("food_name") or name
        if label:
            counts[f"name:{label.lower()}"] += 1
    return counts


def _preference(c: Candidate, profile: Profile) -> tuple[float, str | None]:
    name = c.name.lower()
    if any(liked.lower() in name for liked in profile.liked_foods or []):
        return 1.0, "Matches foods you like."
    if c.cuisine and any(c.cuisine.replace("_", " ") in cu.lower() for cu in profile.cuisines or []):
        return 0.75, "From a cuisine you prefer."
    return 0.4, None


def _is_disliked(c: Candidate, profile: Profile) -> bool:
    name = c.name.lower()
    return any(d.lower() in name for d in profile.disliked_foods or [] if d.strip())


@dataclass
class Ranked:
    candidate: Candidate
    score: float
    reasons: list[str]
    warnings: list[str]


def rank(
    candidates: list[Candidate],
    *,
    safety_ctx: SafetyContext,
    profile: Profile,
    meal_period: str,
    budgets: dict[str, float],
    per_meal_price_budget: float | None,
    recent: Counter[str],
    weights: dict[str, float],
) -> tuple[list[Ranked], int]:
    """Returns (ranked items, excluded_count). Exclusions happen before scoring."""
    excluded = 0
    admitted: list[tuple[Candidate, list[str]]] = []
    for c in candidates:
        result = evaluate(c.safety_item, safety_ctx)
        if result.excluded or _is_disliked(c, profile):
            excluded += 1
            continue
        admitted.append((c, result.warnings))

    known = [(c, w) for c, w in admitted if c.nutrients.get("kcal") is not None]
    pool = known or admitted  # unknown energy only if nothing else qualifies

    ranked: list[Ranked] = []
    for c, safety_warnings in pool:
        pref, pref_reason = _preference(c, profile)
        times = recent.get(c.key, 0) or recent.get(f"name:{c.name.lower()}", 0)
        factors = scoring.FactorScores(
            nutrition_fit=scoring.nutrition_fit(
                c.nutrients.get("kcal"),
                c.nutrients.get("protein_g"),
                c.nutrients.get("fibre_g"),
                kcal_budget=budgets["kcal"],
                protein_budget=budgets["protein_g"],
                fibre_budget=budgets["fibre_g"],
            ),
            preference=pref,
            budget=scoring.budget_fit(c.price_inr, per_meal_price_budget),
            time_fit=scoring.time_fit(c.mode, c.minutes, profile.cooking_time_minutes, profile.can_cook),
            variety=scoring.variety(times),
            confidence=scoring.CONFIDENCE_SCORES.get(c.confidence, 0.2),
        )
        reasons: list[str] = []
        kcal = c.nutrients.get("kcal")
        if kcal is not None and budgets["kcal"] > 0 and factors.nutrition_fit >= 0.6:
            reasons.append(f"About {kcal:.0f} kcal, close to your ~{budgets['kcal']:.0f} kcal budget for this meal.")
        elif kcal is not None and budgets["kcal"] <= 0:
            reasons.append(f"A lighter option at about {kcal:.0f} kcal.")
        protein = c.nutrients.get("protein_g") or 0
        if budgets["protein_g"] > 0 and protein >= 0.3 * budgets["protein_g"]:
            reasons.append(f"Good protein source ({protein:.0f} g per serving).")
        if (c.nutrients.get("fibre_g") or 0) >= 4:
            reasons.append("High in fibre.")
        if pref_reason:
            reasons.append(pref_reason)
        if times == 0:
            reasons.append("Adds variety: not eaten in the last 3 days.")
        warnings = list(safety_warnings) + list(c.extra_warnings)
        if kcal is None:
            warnings.append("Energy value unknown; nutrition could not be checked.")
        elif c.confidence in ("estimated", "unknown"):
            warnings.append("Nutrition values are estimates.")
        ranked.append(Ranked(c, scoring.weighted_score(factors, weights), reasons, list(dict.fromkeys(warnings))))
    ranked.sort(key=lambda r: (-r.score, r.candidate.name))
    return ranked, excluded


def recommend(
    db: Session, user: User, *, meal_period: str | None = None, mode: str = "all", limit: int = 5
) -> RecommendationResponse:
    profile = ensure_profile(db, user)
    ledger = build_ledger(db, user)
    period = meal_period or ledger.current_meal_period or "lunch"
    remaining_periods = ledger.remaining_meal_periods or [period]
    remaining = ledger.remaining
    budgets = {
        key: scoring.meal_budget(getattr(remaining, key) or 0.0, period, remaining_periods)
        if getattr(remaining, key) is not None
        else 0.0
        for key in ("kcal", "protein_g", "fibre_g")
    }
    if ledger.target is None:  # no targets yet: use a neutral reference meal
        budgets = {"kcal": 500.0, "protein_g": 15.0, "fibre_g": 6.0}
    price_budget = (
        profile.budget_per_day_inr * scoring.MEAL_SHARES.get(period, 0.1) if profile.budget_per_day_inr else None
    )
    modes = list(CANDIDATE_SOURCES) if mode == "all" else [mode]
    source_ctx = SourceContext(db=db, user=user, profile=profile, meal_period=period, limit=limit)
    candidates: list[Candidate] = []
    for m in modes:
        source = CANDIDATE_SOURCES.get(m)
        if source is not None:
            candidates.extend(source(source_ctx))

    safety_ctx = build_context(db, user)
    weights = dict(get_settings().reco_weights)
    ranked, excluded = rank(
        candidates,
        safety_ctx=safety_ctx,
        profile=profile,
        meal_period=period,
        budgets=budgets,
        per_meal_price_budget=price_budget,
        recent=_recent_counts(db, user.id),
        weights=weights,
    )
    items = [
        Recommendation(
            food_id=r.candidate.food_id,
            recipe_id=r.candidate.recipe_id,
            name=r.candidate.name,
            mode=r.candidate.mode,  # type: ignore[arg-type]
            serving=RecoServing(label=r.candidate.serving_label, grams=r.candidate.serving_grams),
            nutrients=Nutrients(**r.candidate.nutrients),
            confidence=r.candidate.confidence,  # type: ignore[arg-type]
            data_source=r.candidate.data_source,
            score=r.score,
            reasons=r.reasons,
            warnings=r.warnings,
            price_inr=r.candidate.price_inr,
            provider=r.candidate.provider,
            availability=r.candidate.availability,  # type: ignore[arg-type]
            is_mock=r.candidate.is_mock,
            external_item_id=r.candidate.external_item_id,
        )
        for r in ranked[:limit]
    ]
    return RecommendationResponse(
        meal_period=period,
        remaining=remaining,
        supervision_notice=SUPERVISION_NOTICE if safety_ctx.requires_supervision else None,
        items=items,
        excluded_count=excluded,
        weights=weights,
    )

"""Turn free text into unsaved food-log drafts using the deterministic parser."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.models.food import Food
from app.models.user import User
from app.schemas.common import Nutrients
from app.schemas.food import FoodLogDraft, ParseTextOut
from app.services.foods import find_by_spelling, find_by_words, lookup_by_name, per_100g, search_foods, serving_options
from app.services.ledger.logs import localise, windows_for
from app.services.ledger.meal_periods import detect_meal_period
from app.services.nutrition.conversion import UnknownUnit, scale_per_100g, to_grams
from app.services.parser import ParsedSegment, candidate_names, parse_segment, split_segments
from app.services.profile import ensure_profile
from app.services.safety.engine import build_context, evaluate, item_from_food


def find_food(db: Session, food_text: str) -> Food | None:
    names = candidate_names(food_text)
    for name in names:
        food = lookup_by_name(db, name)
        if food is not None:
            return food
    for name in reversed(names):  # singular form is the better substring query
        matches = search_foods(db, q=name)
        if matches:
            return matches[0]
    return find_by_words(db, food_text)


def parse_text(db: Session, user: User, text: str, now: datetime | None = None) -> ParseTextOut:
    return drafts_for(db, user, [parse_segment(s) for s in split_segments(text)], now=now)


def drafts_for(
    db: Session,
    user: User,
    segments: list[ParsedSegment],
    *,
    extra_warning: str | None = None,
    now: datetime | None = None,
) -> ParseTextOut:
    profile = ensure_profile(db, user)
    _, local_now = localise(profile, now or datetime.now(UTC))
    meal_period = detect_meal_period(local_now.time(), windows_for(db, user.id))
    safety_ctx = build_context(db, user)
    drafts: list[FoodLogDraft] = []
    unmatched: list[str] = []
    for parsed in segments:
        segment = parsed.source_text
        food = find_food(db, parsed.food_text) if parsed.food_text else None
        respelled = None
        if food is None and parsed.food_text:
            respelled = food = find_by_spelling(db, parsed.food_text)
        if food is None:
            unmatched.append(segment)
            continue
        options = serving_options(food)
        warnings: list[str] = [extra_warning] if extra_warning else []
        if respelled is not None:
            warnings.append(f"You typed '{parsed.food_text}'. Check that {food.name} is right.")
        unit = parsed.unit or (options[0].unit if options else "g")
        quantity = parsed.quantity
        if not options and unit not in ("g", "ml"):
            unit, quantity = "g", 100.0
            warnings.append("No serving size known; assumed 100 g.")
        try:
            grams = to_grams(quantity, unit, options)
        except UnknownUnit:
            warnings.append(f"'{parsed.unit}' is not a known serving for {food.name}; used {options[0].label}.")
            unit = options[0].unit
            grams = to_grams(quantity, unit, options)
        if grams.density_assumed:
            warnings.append("Assumed 1 ml = 1 g.")
        if parsed.note:
            warnings.append(f"Not counted: ({parsed.note}). Add it separately if you ate it too.")
        safety = evaluate(item_from_food(food), safety_ctx)
        warnings.extend(safety.reasons + safety.warnings)
        drafts.append(
            FoodLogDraft(
                food_id=food.id,
                name=food.name,
                quantity=quantity,
                unit=unit,
                serving_label=grams.serving.label,
                grams=grams.grams,
                nutrients=Nutrients(**scale_per_100g(per_100g(food), grams.grams)),
                confidence=food.confidence,  # type: ignore[arg-type]
                data_source=food.data_source,
                meal_period=meal_period,
                source_text=segment,
                warnings=list(dict.fromkeys(warnings)),
            )
        )
    return ParseTextOut(drafts=drafts, unmatched=unmatched)

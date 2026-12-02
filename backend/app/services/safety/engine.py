"""Deterministic safety layer. Runs before ranking and is never overridden.

Unknown allergen data is "unknown", never "safe". Only `approved` safety rules run.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decrypt_field
from app.models.admin import SafetyRule
from app.models.food import AllergenSynonym, Food
from app.models.profile import Consent, HealthProfile, Profile, UserAllergy
from app.models.user import User
from app.seed.catalogue import ALLERGEN_SYNONYMS, SYNONYM_EXCEPTIONS
from app.services.diet import diet_allows
from app.services.profile import supervision_for

Verdict = Literal["exclude", "warn", "ok"]

UNKNOWN_ALLERGEN_WARNING = "Allergen information unknown - not verified safe."
CROSS_CONTACT_WARNING = "Restaurant food may have cross-contact with allergens; confirm with the restaurant."
NO_KNOWN_CONFLICT = "No known conflict with your declared allergies and diet (not a guarantee)."
MEDICATION_DISCLAIMER = "Medication interaction checks are limited and not comprehensive."
BLOCKING_SEVERITIES = ("allergy", "intolerance")

ALLERGEN_LABELS = {
    "milk": "milk/dairy",
    "egg": "egg",
    "peanut": "peanut",
    "tree_nut": "tree nuts",
    "soy": "soy",
    "wheat_gluten": "wheat/gluten",
    "fish": "fish",
    "shellfish": "shellfish",
    "sesame": "sesame",
    "mustard": "mustard",
    "celery": "celery",
    "lupin": "lupin",
    "sulphite": "sulphites",
    "mollusc": "molluscs",
}


@dataclass(frozen=True)
class SafetyItem:
    name: str
    diet_type: str | None
    allergens: list[tuple[str, str]] = field(default_factory=list)  # (code, contains|may_contain)
    allergen_status: str = "unknown"
    ingredient_names: list[str] = field(default_factory=list)
    is_provider_item: bool = False
    food_id: uuid.UUID | None = None


@dataclass(frozen=True)
class RuleView:
    id: uuid.UUID
    effect: str
    message: str
    trigger: Mapping[str, Any]


@dataclass
class SafetyContext:
    allergies: dict[str, str] = field(default_factory=dict)  # code -> severity
    diet_type: str | None = None
    synonyms: dict[str, list[str]] = field(default_factory=lambda: {k: list(v) for k, v in ALLERGEN_SYNONYMS.items()})
    exceptions: dict[str, list[str]] = field(default_factory=lambda: {k: list(v) for k, v in SYNONYM_EXCEPTIONS.items()})
    rules: list[RuleView] = field(default_factory=list)
    health_text: str = ""  # lower-cased conditions + medications; server-side only, never returned
    requires_supervision: bool = False

    @property
    def blocking_allergies(self) -> list[str]:
        return sorted(c for c, s in self.allergies.items() if s in BLOCKING_SEVERITIES)


@dataclass
class SafetyResult:
    verdict: Verdict
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    matched_allergens: list[str] = field(default_factory=list)
    escalate: bool = False

    @property
    def excluded(self) -> bool:
        return self.verdict == "exclude"


def _term_pattern(terms: Iterable[str]) -> re.Pattern[str] | None:
    cleaned = sorted({t.strip().lower() for t in terms if t and t.strip()}, key=len, reverse=True)
    if not cleaned:
        return None
    return re.compile(r"\b(" + "|".join(re.escape(t) for t in cleaned) + r")(e?s)?\b")


def synonym_match(code: str, text: str, ctx: SafetyContext) -> str | None:
    """Return the matched synonym for `code` in `text`, ignoring known exceptions."""
    lowered = text.lower()
    for phrase in ctx.exceptions.get(code, []):
        lowered = lowered.replace(phrase.lower(), " ")
    pattern = _term_pattern(ctx.synonyms.get(code, []))
    if pattern is None:
        return None
    m = pattern.search(lowered)
    return m.group(1) if m else None


def _rule_applies(rule: RuleView, food_text: str, ctx: SafetyContext) -> bool:
    food_terms = rule.trigger.get("food_terms") or []
    pattern = _term_pattern(food_terms)
    if pattern is None or not pattern.search(food_text.lower()):
        return False
    person_terms = [*(rule.trigger.get("medication_terms") or []), *(rule.trigger.get("condition_terms") or [])]
    if not person_terms:
        return True
    person_pattern = _term_pattern(person_terms)
    return bool(person_pattern and ctx.health_text and person_pattern.search(ctx.health_text))


def evaluate(item: SafetyItem, ctx: SafetyContext) -> SafetyResult:
    result = SafetyResult(verdict="ok")
    text = " ; ".join([item.name, *item.ingredient_names])
    declared = {code: presence for code, presence in item.allergens}

    for code, severity in sorted(ctx.allergies.items()):
        label = ALLERGEN_LABELS.get(code, code)
        presence = declared.get(code)
        via = synonym_match(code, text, ctx)
        if severity in BLOCKING_SEVERITIES:
            if presence == "contains" or via:
                result.verdict = "exclude"
                result.matched_allergens.append(code)
                detail = f" (ingredient: {via})" if via and presence != "contains" else ""
                result.reasons.append(f"Contains {label}, which you listed as an {severity}{detail}.")
            elif presence == "may_contain":
                result.warnings.append(f"May contain {label}.")
                result.matched_allergens.append(code)
        elif presence or via:
            result.warnings.append(f"Contains {label}, which you prefer to avoid.")

    if ctx.blocking_allergies:
        if item.allergen_status != "declared":
            result.warnings.append(UNKNOWN_ALLERGEN_WARNING)
        if item.is_provider_item:
            result.warnings.append(CROSS_CONTACT_WARNING)

    if item.diet_type is not None and ctx.diet_type and not diet_allows(ctx.diet_type, item.diet_type, item.ingredient_names):
        result.verdict = "exclude"
        result.reasons.append(f"Does not fit your {ctx.diet_type.replace('_', '-')} diet.")
    if item.diet_type is None and ctx.diet_type and ctx.diet_type != "non_veg":
        result.warnings.append("Diet suitability unknown.")

    for rule in ctx.rules:
        if not _rule_applies(rule, text, ctx):
            continue
        if rule.effect == "exclude":
            result.verdict = "exclude"
            result.reasons.append(rule.message)
        else:
            result.warnings.append(rule.message)
            result.escalate = result.escalate or rule.effect == "escalate"

    if result.verdict == "ok" and result.warnings:
        result.verdict = "warn"
    # De-duplicate while keeping order.
    result.warnings = list(dict.fromkeys(result.warnings))
    result.matched_allergens = sorted(set(result.matched_allergens))
    return result


# ------------------------------------------------------------------ loaders


def item_from_food(food: Food, *, is_provider_item: bool = False) -> SafetyItem:
    return SafetyItem(
        name=food.name,
        diet_type=food.diet_type,
        allergens=[(a.allergen_code, a.presence) for a in food.allergens],
        allergen_status=food.allergen_status,
        ingredient_names=[i.ingredient_name for i in food.ingredients],
        is_provider_item=is_provider_item,
        food_id=food.id,
    )


def build_context(db: Session, user: User) -> SafetyContext:
    profile = db.get(Profile, user.id)
    allergies = {
        a.allergen_code: a.severity for a in db.scalars(select(UserAllergy).where(UserAllergy.user_id == user.id))
    }
    synonyms: dict[str, list[str]] = {k: list(v) for k, v in ALLERGEN_SYNONYMS.items()}
    for syn in db.scalars(select(AllergenSynonym)):
        synonyms.setdefault(syn.allergen_code, [])
        if syn.term not in synonyms[syn.allergen_code]:
            synonyms[syn.allergen_code].append(syn.term)
    rules = [
        RuleView(id=r.id, effect=r.effect, message=r.message, trigger=r.trigger or {})
        for r in db.scalars(select(SafetyRule).where(SafetyRule.status == "approved"))
    ]
    health_text = ""
    health = db.get(HealthProfile, user.id)
    consent = db.scalar(
        select(Consent.id).where(
            Consent.user_id == user.id, Consent.consent_type == "health_data", Consent.revoked_at.is_(None)
        )
    )
    if health is not None and consent is not None and rules:
        parts = [decrypt_field(health.conditions_enc), decrypt_field(health.medications_enc)]
        health_text = " ".join(p for p in parts if p).lower()
    return SafetyContext(
        allergies=allergies,
        diet_type=profile.diet_type if profile else None,
        synonyms=synonyms,
        rules=rules,
        health_text=health_text,
        requires_supervision=supervision_for(db, user.id).requires_supervision,
    )


def allergy_conflicts(item: SafetyItem, ctx: SafetyContext) -> list[str]:
    """Reasons this item conflicts with declared allergies only (not diet or other rules)."""
    result = evaluate(item, replace(ctx, diet_type=None, rules=[]))
    return result.reasons if result.excluded else []


def result_out(item: SafetyItem, result: SafetyResult) -> dict[str, Any]:
    if result.excluded:
        summary = "Not recommended for you: " + " ".join(result.reasons)
    elif result.warnings:
        summary = "Check before eating: " + " ".join(result.warnings)
    else:
        summary = NO_KNOWN_CONFLICT
    return {
        "food_id": item.food_id,
        "name": item.name,
        "verdict": result.verdict,
        "excluded": result.excluded,
        "reasons": result.reasons,
        "warnings": result.warnings,
        "matched_allergens": result.matched_allergens,
        "allergen_status": "declared" if item.allergen_status == "declared" else "unknown",
        "escalate": result.escalate,
        "summary": summary,
        "disclaimer": MEDICATION_DISCLAIMER,
    }

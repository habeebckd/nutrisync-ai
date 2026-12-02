"""Eligibility for automated targets (NUTRITION_ENGINE: Eligibility and supervision)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

SUPERVISION_NOTICE = "Please follow targets from your doctor or dietitian."


@dataclass(frozen=True)
class SupervisionInput:
    age: int | None = None
    bmi: float | None = None
    goal: str | None = None
    is_pregnant: bool = False
    is_breastfeeding: bool = False
    eating_disorder_history: bool = False
    has_medical_conditions: bool = False


@dataclass(frozen=True)
class SupervisionResult:
    requires_supervision: bool
    reasons: list[str] = field(default_factory=list)


def age_on(birth_date: date, on: date) -> int:
    years = on.year - birth_date.year
    if (on.month, on.day) < (birth_date.month, birth_date.day):
        years -= 1
    return years


def bmi(weight_kg: float, height_cm: float) -> float:
    metres = height_cm / 100.0
    return weight_kg / (metres * metres)


def evaluate_supervision(data: SupervisionInput) -> SupervisionResult:
    reasons: list[str] = []
    if data.age is not None and data.age < 18:
        reasons.append("Under 18: automated targets are not provided for minors.")
    if data.age is not None and data.age > 80:
        reasons.append("Over 80: targets should come from a clinician.")
    if data.is_pregnant or data.is_breastfeeding:
        reasons.append("Pregnancy or breastfeeding: needs professional guidance.")
    if data.eating_disorder_history:
        reasons.append("History of disordered eating: needs professional guidance.")
    if data.bmi is not None and data.bmi < 18.5 and data.goal == "lose_weight":
        reasons.append("BMI below 18.5 with a weight-loss goal: needs professional guidance.")
    if data.has_medical_conditions:
        reasons.append("A medical condition was declared: needs professional guidance.")
    return SupervisionResult(requires_supervision=bool(reasons), reasons=reasons)

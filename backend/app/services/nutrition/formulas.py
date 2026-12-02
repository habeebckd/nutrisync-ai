"""Deterministic nutrition formulas (`mifflin_st_jeor_v1`).

Pure functions only: no I/O, no randomness. See docs/NUTRITION_ENGINE.md.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any

FORMULA_VERSION = "mifflin_st_jeor_v1"

ACTIVITY_FACTORS: dict[str, float] = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}

PROTEIN_G_PER_KG: dict[str, float] = {
    "maintain": 1.0,
    "healthy_eating": 1.0,
    "lose_weight": 1.2,
    "gain_muscle": 1.6,
}
PROTEIN_MAX_G_PER_KG = 2.0

FAT_SHARE = 0.27
FAT_MIN_SHARE = 0.20
CARBS_MIN_G = 130.0
FIBRE_G_PER_1000_KCAL = 14.0
FIBRE_MIN_G = 25.0
WATER_ML_PER_KG = 35.0
WATER_MIN_ML = 1500.0
WATER_MAX_ML = 4000.0
WATER_ACTIVE_BONUS_ML = 500.0


def round_to(value: float, step: float) -> float:
    """Round half up to the nearest `step` (avoids banker's rounding)."""
    return math.floor(value / step + 0.5) * step


def bmr_mifflin_st_jeor(weight_kg: float, height_cm: float, age: int, sex: str | None) -> float:
    base = 10 * weight_kg + 6.25 * height_cm - 5 * age
    if sex == "male":
        return base + 5
    if sex == "female":
        return base - 161
    return base - 78  # average of the male and female constants


def tdee(bmr: float, activity_level: str) -> float:
    return bmr * ACTIVITY_FACTORS[activity_level]


def energy_floor(bmr: float, sex: str | None) -> float:
    return max(bmr, 1500.0 if sex == "male" else 1200.0)


def energy_target(bmr: float, tdee_kcal: float, goal: str, sex: str | None) -> tuple[float, list[str]]:
    notes: list[str] = []
    if goal == "lose_weight":
        deficit = min(0.15 * tdee_kcal, 500.0)
        floor = energy_floor(bmr, sex)
        energy = tdee_kcal - deficit
        if energy < floor:
            notes.append(f"Energy raised to the safety floor of {floor:.0f} kcal.")
            energy = floor
        if energy > tdee_kcal:
            notes.append("Safety floor is above maintenance; target capped at maintenance (no deficit).")
            energy = tdee_kcal
        rounded = round_to(energy, 10)
        if rounded < floor <= tdee_kcal:
            rounded = math.ceil(floor / 10) * 10
        notes.append(f"Weight-loss deficit of {tdee_kcal - rounded:.0f} kcal (max 15 % of TDEE, max 500 kcal).")
        return rounded, notes
    if goal == "gain_muscle":
        surplus = min(0.10 * tdee_kcal, 300.0)
        notes.append(f"Muscle-gain surplus of {surplus:.0f} kcal (10 % of TDEE, max 300 kcal).")
        return round_to(tdee_kcal + surplus, 10), notes
    return round_to(tdee_kcal, 10), notes


def protein_target(weight_kg: float, height_cm: float, goal: str) -> tuple[float, list[str]]:
    notes: list[str] = []
    per_kg = min(PROTEIN_G_PER_KG[goal], PROTEIN_MAX_G_PER_KG)
    metres = height_cm / 100.0
    current_bmi = weight_kg / (metres * metres)
    basis = weight_kg
    if current_bmi > 30:
        basis = 25.0 * metres * metres
        notes.append(f"BMI above 30: protein based on {basis:.1f} kg (weight at BMI 25).")
    notes.append(f"Protein {per_kg:g} g per kg body weight.")
    return round_to(per_kg * basis, 1), notes


def macro_split(energy_kcal: float, protein_g: float) -> tuple[float, float, list[str]]:
    """Returns (carbs_g, fat_g, notes)."""
    notes: list[str] = []
    fat_kcal = FAT_SHARE * energy_kcal
    carbs_kcal = energy_kcal - protein_g * 4 - fat_kcal
    if carbs_kcal / 4 < CARBS_MIN_G:
        shortfall = CARBS_MIN_G * 4 - carbs_kcal
        reducible = fat_kcal - FAT_MIN_SHARE * energy_kcal
        reduction = min(shortfall, reducible)
        fat_kcal -= reduction
        carbs_kcal += reduction
        notes.append("Fat reduced toward 20 % of energy to reach the 130 g carbohydrate minimum.")
        if carbs_kcal / 4 < CARBS_MIN_G:
            notes.append("Carbohydrate is below 130 g because protein needs are high relative to energy.")
    return round_to(max(carbs_kcal, 0.0) / 4, 1), round_to(fat_kcal / 9, 1), notes


def fibre_target(energy_kcal: float) -> float:
    return round_to(max(FIBRE_G_PER_1000_KCAL * energy_kcal / 1000.0, FIBRE_MIN_G), 1)


def water_target(weight_kg: float, activity_level: str) -> float:
    water = min(max(WATER_ML_PER_KG * weight_kg, WATER_MIN_ML), WATER_MAX_ML)
    if activity_level in ("active", "very_active"):
        water += WATER_ACTIVE_BONUS_ML
    return round_to(water, 10)


@dataclass(frozen=True)
class TargetInputs:
    weight_kg: float
    height_cm: float
    age: int
    sex: str | None
    activity_level: str
    goal: str

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["sex_for_calculation"] = data.pop("sex")
        metres = self.height_cm / 100.0
        data["bmi"] = round(self.weight_kg / (metres * metres), 1)
        return data


@dataclass(frozen=True)
class TargetResult:
    formula: str
    bmr_kcal: float
    tdee_kcal: float
    energy_kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fibre_g: float
    water_ml: float
    restricted: bool
    restriction_reason: str | None
    assumptions: list[str] = field(default_factory=list)
    inputs: dict[str, Any] = field(default_factory=dict)


def compute_targets(
    inputs: TargetInputs, *, restricted: bool = False, restriction_reason: str | None = None
) -> TargetResult:
    assumptions: list[str] = ["Formula: Mifflin-St Jeor (1990) BMR x activity factor."]
    if inputs.sex is None:
        assumptions.append("Sex not specified: BMR uses the average of the male and female equations.")
    bmr = bmr_mifflin_st_jeor(inputs.weight_kg, inputs.height_cm, inputs.age, inputs.sex)
    tdee_kcal = tdee(bmr, inputs.activity_level)
    assumptions.append(f"Activity factor {ACTIVITY_FACTORS[inputs.activity_level]} ({inputs.activity_level}).")

    goal = inputs.goal
    if restricted:
        goal = "maintain"
        assumptions.append("Supervision required: maintenance energy, no deficit or surplus.")
    energy, notes = energy_target(bmr, tdee_kcal, goal, inputs.sex)
    assumptions += notes
    protein, notes = protein_target(inputs.weight_kg, inputs.height_cm, goal)
    assumptions += notes
    carbs, fat, notes = macro_split(energy, protein)
    assumptions += notes
    assumptions.append("Fat 27 % of energy; carbohydrate is the remainder.")
    assumptions.append("Fibre 14 g per 1000 kcal (minimum 25 g).")
    assumptions.append("Water is an estimate: 35 ml/kg, 1500-4000 ml, +500 ml if active.")
    return TargetResult(
        formula=FORMULA_VERSION,
        bmr_kcal=round(bmr, 1),
        tdee_kcal=round(tdee_kcal, 1),
        energy_kcal=energy,
        protein_g=protein,
        carbs_g=carbs,
        fat_g=fat,
        fibre_g=fibre_target(energy),
        water_ml=water_target(inputs.weight_kg, inputs.activity_level),
        restricted=restricted,
        restriction_reason=restriction_reason,
        assumptions=assumptions,
        inputs=inputs.as_dict(),
    )

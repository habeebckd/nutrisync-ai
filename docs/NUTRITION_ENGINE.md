# Nutrition Engine

Module: `backend/app/services/nutrition/`. Pure, deterministic functions with unit tests. The LLM never computes these numbers.
Formula version string: `mifflin_st_jeor_v1`. Every target row stores `formula`, `inputs`, `assumptions` and `version`.

## Eligibility and supervision

`requires_supervision` is true when any of:

- age < 18 (minors) or age > 80
- `is_pregnant` true (or breastfeeding)
- `eating_disorder_history` true
- BMI < 18.5 with goal `lose_weight`
- any declared medical condition (text present in `conditions_enc`)

When supervised: `restricted = true`, energy target = maintenance TDEE (no deficit/surplus), and the UI shows "Please follow targets from your doctor or dietitian." Users can store professional targets via `POST /targets/professional`, which always win over calculated ones.

## Formulas

**BMR (Mifflin–St Jeor, 1990)** — weight kg, height cm, age years:

- male: `10w + 6.25h − 5a + 5`
- female: `10w + 6.25h − 5a − 161`
- not specified: average of both (`10w + 6.25h − 5a − 78`), recorded in assumptions.

**TDEE** = BMR × activity factor: sedentary 1.2, light 1.375, moderate 1.55, active 1.725, very_active 1.9.

**Energy target** (unrestricted adults):

| goal | adjustment | floor |
|------|-----------|-------|
| maintain / healthy_eating | 0 | — |
| lose_weight | −15 % of TDEE, max −500 kcal | never below `max(BMR, 1200 female/unspecified, 1500 male)` |
| gain_muscle | +10 % of TDEE, max +300 kcal | — |

Rounded to nearest 10 kcal.

**Protein** g/kg body weight: maintain/healthy 1.0, lose 1.2, gain_muscle 1.6 (capped at 2.0 g/kg). Uses current weight; if BMI > 30, uses weight at BMI 25 for the calculation (assumption recorded).
**Fat**: 27 % of energy ÷ 9.
**Carbohydrate**: remainder ÷ 4 (minimum 130 g; if the remainder is below, fat is reduced toward 20 %).
**Fibre**: 14 g per 1000 kcal (min 25 g).
**Water**: 35 ml/kg, clamped 1500–4000 ml, plus 500 ml if activity ≥ active. Labelled "estimate".

## Serving conversion

`grams = quantity × serving.grams` (unit `g` → quantity; `ml` assumes density 1.0 and records it).
`nutrient = per_100g × grams / 100 × consumed_fraction`. Any null per-100 g value yields null (unknown), never 0.
Composite foods without per-100 g values are computed from `food_ingredients` (confidence `calculated`).

## Ledger

- Day boundary = midnight in the profile timezone (`zoneinfo`). `local_date` stored at write time.
- Night-shift users: meal windows may cross midnight; the meal period is detected from the window containing local time; logs keep the calendar `local_date`.
- `consumed` sums confirmed logs; null nutrients are excluded from sums and counted in `uncertainty.unknown_items`.
- `remaining = max(target − consumed, 0)`.
- Over target: neutral guidance ("You've reached today's estimated energy target. If you're still hungry, vegetables, dal or a glass of buttermilk are lighter options.") — never suggests skipping meals or exercise to compensate.

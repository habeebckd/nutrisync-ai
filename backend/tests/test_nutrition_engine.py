from __future__ import annotations

from datetime import time

import pytest

from app.services.diet import diet_allows
from app.services.ledger.meal_periods import Window, detect_meal_period, in_window
from app.services.nutrition.conversion import (
    ServingOption,
    UnknownUnit,
    per_100g_from_ingredients,
    scale_per_100g,
    sum_nutrients,
    to_grams,
)
from app.services.nutrition.formulas import (
    TargetInputs,
    bmr_mifflin_st_jeor,
    compute_targets,
    macro_split,
    protein_target,
    water_target,
)
from app.services.nutrition.supervision import SupervisionInput, evaluate_supervision


def test_bmr_variants() -> None:
    assert bmr_mifflin_st_jeor(80, 180, 30, "male") == pytest.approx(1780)
    assert bmr_mifflin_st_jeor(60, 160, 32, "female") == pytest.approx(1279)
    # Unspecified uses the average constant (-78).
    assert bmr_mifflin_st_jeor(70, 170, 40, None) == pytest.approx(700 + 1062.5 - 200 - 78)


def test_maintenance_targets_full() -> None:
    r = compute_targets(TargetInputs(60, 160, 32, "female", "light", "maintain"))
    assert r.formula == "mifflin_st_jeor_v1"
    assert r.bmr_kcal == pytest.approx(1279)
    assert r.tdee_kcal == pytest.approx(1758.6, abs=0.1)
    assert r.energy_kcal == 1760
    assert r.protein_g == 60
    assert r.fat_g == 53  # macros rounded to whole grams
    assert r.carbs_g == 261
    assert r.fibre_g == 25
    assert r.water_ml == 2100
    assert r.restricted is False
    assert r.inputs["bmi"] == pytest.approx(23.4)


def test_weight_loss_deficit() -> None:
    r = compute_targets(TargetInputs(80, 180, 30, "male", "moderate", "lose_weight"))
    assert r.tdee_kcal == pytest.approx(2759)
    assert r.energy_kcal == 2350  # 2759 - 413.85, rounded to 10
    assert r.protein_g == 96  # 1.2 g/kg


def test_weight_loss_deficit_capped_at_500() -> None:
    r = compute_targets(TargetInputs(110, 190, 30, "male", "very_active", "lose_weight"))
    assert r.tdee_kcal - r.energy_kcal == pytest.approx(500, abs=5)


def test_weight_loss_floor() -> None:
    r = compute_targets(TargetInputs(45, 150, 30, "female", "sedentary", "lose_weight"))
    assert r.energy_kcal == 1200
    assert any("floor" in a for a in r.assumptions)


def test_floor_never_exceeds_maintenance() -> None:
    r = compute_targets(TargetInputs(40, 145, 60, "female", "sedentary", "lose_weight"))
    assert r.energy_kcal == 1010  # TDEE 1014.3: no deficit possible, no surplus either
    assert r.energy_kcal <= r.tdee_kcal


def test_muscle_gain_surplus() -> None:
    r = compute_targets(TargetInputs(70, 175, 25, "male", "active", "gain_muscle"))
    assert r.energy_kcal == 3180
    assert r.protein_g == 112  # 1.6 g/kg
    assert r.water_ml == 2950  # 2450 + 500 active bonus


def test_restricted_uses_maintenance() -> None:
    r = compute_targets(
        TargetInputs(80, 180, 30, "male", "moderate", "lose_weight"), restricted=True, restriction_reason="minor"
    )
    assert r.energy_kcal == 2760
    assert r.restricted and r.restriction_reason == "minor"
    assert r.protein_g == 80  # maintenance protein


def test_protein_bmi_over_30_uses_bmi_25_weight() -> None:
    grams, notes = protein_target(100, 170, "maintain")
    assert grams == 72  # 25 * 1.7^2 = 72.25
    assert any("BMI above 30" in n for n in notes)


def test_carbs_minimum_reduces_fat() -> None:
    carbs, fat, notes = macro_split(1200, 150)
    assert fat == 27  # reduced to 20 % of energy (26.7 g)
    assert carbs == pytest.approx(90)
    assert len(notes) == 2


def test_water_clamps() -> None:
    assert water_target(30, "light") == 1500
    assert water_target(150, "sedentary") == 4000
    assert water_target(150, "active") == 4500


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (SupervisionInput(age=17), True),
        (SupervisionInput(age=81), True),
        (SupervisionInput(age=30, bmi=17.5, goal="lose_weight"), True),
        (SupervisionInput(age=30, bmi=17.5, goal="maintain"), False),
        (SupervisionInput(age=30, is_breastfeeding=True), True),
        (SupervisionInput(age=30, has_medical_conditions=True), True),
        (SupervisionInput(age=30, bmi=22, goal="lose_weight"), False),
    ],
)
def test_supervision_rules(data: SupervisionInput, expected: bool) -> None:
    assert evaluate_supervision(data).requires_supervision is expected


def test_serving_conversions() -> None:
    servings = [ServingOption("katori", "1 katori", 150), ServingOption("piece", "1 roti", 40)]
    assert to_grams(2, "piece", servings).grams == 80
    assert to_grams(1.5, "katori", servings).grams == 225
    assert to_grams(120, "g", servings).grams == 120
    ml = to_grams(250, "ml", servings)
    assert ml.grams == 250 and ml.density_assumed
    with pytest.raises(UnknownUnit) as exc:
        to_grams(1, "plate", servings)
    assert "katori" in exc.value.available


def test_scaling_and_unknowns() -> None:
    per100 = {"kcal": 290, "protein_g": 9.6, "carbs_g": 47, "fat_g": None, "fibre_g": 5.2}
    out = scale_per_100g(per100, 80, 0.5)
    assert out["kcal"] == pytest.approx(116)
    assert out["fat_g"] is None  # unknown stays unknown, never 0


def test_sum_nutrients_counts_unknown_items() -> None:
    totals, unknown = sum_nutrients(
        [{"kcal": 100, "protein_g": 5, "carbs_g": 10, "fat_g": 2, "fibre_g": 1}, {"kcal": None, "protein_g": 3}]
    )
    assert totals["kcal"] == 100 and totals["protein_g"] == 8
    assert unknown == 1


def test_composite_from_ingredients() -> None:
    rice = {"kcal": 360, "protein_g": 7, "carbs_g": 79, "fat_g": 0.5, "fibre_g": 1.3}
    ghee = {"kcal": 900, "protein_g": 0, "carbs_g": 0, "fat_g": 100, "fibre_g": 0}
    out = per_100g_from_ingredients([(90, rice), (10, ghee)])
    assert out is not None and out["kcal"] == pytest.approx(414)
    unknown = per_100g_from_ingredients([(90, rice), (None, ghee)])
    assert unknown is not None and unknown["kcal"] is None


def test_meal_period_detection_midnight_crossing() -> None:
    windows = [
        Window("dinner", time(19, 0), time(22, 0)),
        Window("late_night", time(23, 0), time(2, 0)),
        Window("breakfast", time(7, 0), time(10, 0)),
    ]
    assert in_window(time(1, 30), time(23, 0), time(2, 0))
    assert detect_meal_period(time(0, 15), windows) == "late_night"
    assert detect_meal_period(time(23, 30), windows) == "late_night"
    assert detect_meal_period(time(8, 0), windows) == "breakfast"
    # Gap: falls back to most recently started window.
    assert detect_meal_period(time(4, 0), windows) == "late_night"
    assert detect_meal_period(time(22, 30), windows) == "dinner"
    assert detect_meal_period(time(13, 0), []) == "lunch"


def test_diet_hierarchy() -> None:
    assert diet_allows("non_veg", "egg")
    assert diet_allows("egg", "veg") and not diet_allows("egg", "non_veg")
    assert diet_allows("veg", "jain") and diet_allows("veg", "vegan") and not diet_allows("veg", "egg")
    assert diet_allows("vegan", "vegan") and not diet_allows("vegan", "veg")
    assert diet_allows("jain", "vegan", ["rice", "urad dal", "salt"])
    assert not diet_allows("jain", "vegan", ["rice", "onion"])
    assert not diet_allows("jain", "vegan", [])  # unknown ingredients are never assumed Jain-safe

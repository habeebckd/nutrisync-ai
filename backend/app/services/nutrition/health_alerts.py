"""Plain warnings about food that is high in salt, sugar, fat or energy.

General information for healthy adults, never a diagnosis. Portion limits follow
the UK front-of-pack "high" levels; the daily salt and sugar limits follow WHO.
Numbers are only judged when they are known: missing data is not "healthy".
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.logs import FoodLog
from app.models.profile import HealthProfile, Profile
from app.schemas.food import HealthAlert
from app.services.nutrition.supervision import age_on
from app.services.profile import local_today

# (high in one portion, high per 100 g); drinks have half the limits.
FAT = (21.0, 17.5)
SUGAR = (27.0, 22.5)
SODIUM = (720.0, 600.0)
MIN_GRAMS = 20.0  # a pinch of salt or a single nut is not a portion
DAY_SODIUM_MG = 2000.0
DAY_SUGAR_G = 50.0
DAY_ENERGY = 1.2  # times the target

RISK = {
    "salt": "Eating too much salt often can raise blood pressure, which raises the risk of heart disease and stroke.",
    "sugar": "Eating too much sugar often can cause tooth decay and weight gain, and raise the risk of type 2 diabetes.",
    "fat": "Eating a lot of fatty or fried food often can cause weight gain and raise cholesterol and heart disease risk.",
    "energy": "Often eating more energy than your body uses can lead to weight gain.",
}
TIP = {
    "salt": "Next time try a smaller portion, or go easy on pickle, papad, sauces and added salt.",
    "sugar": "Next time try a smaller portion, less added sugar, or fruit instead.",
    "fat": "Next time try a smaller portion, or a steamed, roasted or grilled choice.",
    "energy": "One day is fine. Eat normally at your next meal and do not skip it.",
}
ISSUE = {
    "salt": "High in salt: about {0:.0f} mg sodium",
    "sugar": "High in sugar: about {0:.0f} g",
    "fat": "High in fat: about {0:.0f} g",
}


def _alert(kind: str, issue: str) -> HealthAlert:
    return HealthAlert(kind=kind, issue=issue, risk=RISK[kind], tip=TIP[kind])  # type: ignore[arg-type]


def allowed_for(db: Session, user_id: object) -> bool:
    """These adult limits can mislead or harm some people, so they are not shown to them."""
    profile = db.get(Profile, user_id)
    health = db.get(HealthProfile, user_id)
    if health and (health.eating_disorder_history or health.is_pregnant or health.is_breastfeeding):
        return False
    return not (profile and profile.birth_date and age_on(profile.birth_date, local_today(profile)) < 18)


def _amounts(log: FoodLog) -> tuple[float | None, dict[str, float | None]]:
    snap: dict[str, Any] = log.nutrition_snapshot or {}
    more = snap.get("health") or {}
    grams = None if log.grams is None else log.grams * log.consumed_fraction

    def of(key: str) -> float | None:
        per = more.get(key)
        return None if per is None or grams is None else per * grams / 100

    return grams, {"salt": of("sodium_mg"), "sugar": of("sugar_g"), "fat": log.fat_g}


def for_log(log: FoodLog) -> list[HealthAlert]:
    grams, amounts = _amounts(log)
    category = ((log.nutrition_snapshot or {}).get("health") or {}).get("category")
    # Natural sugar in fruit and milk, and fat in nuts and plain ingredients, are not the same problem.
    skip = {"fruit": {"sugar"}, "dairy": {"sugar"}, "ingredient": {"fat", "salt"}}.get(category or "", set())
    factor = 0.5 if category == "beverage" else 1.0
    alerts = []
    for kind, (portion, per_100) in (("salt", SODIUM), ("sugar", SUGAR), ("fat", FAT)):
        amount = amounts[kind]
        if amount is None or kind in skip:
            continue
        dense = grams is not None and grams >= MIN_GRAMS and amount / grams * 100 > per_100 * factor
        if amount > portion * factor or dense:
            alerts.append(_alert(kind, ISSUE[kind].format(amount)))
    return alerts


def for_day(logs: list[FoodLog], target_kcal: float | None) -> list[HealthAlert]:
    sodium = sugar = kcal = 0.0
    for log in logs:
        category = ((log.nutrition_snapshot or {}).get("health") or {}).get("category")
        _, amounts = _amounts(log)
        sodium += amounts["salt"] or 0
        sugar += (amounts["sugar"] or 0) if category not in ("fruit", "dairy") else 0
        kcal += log.kcal or 0
    alerts = []
    if sodium > DAY_SODIUM_MG:
        alerts.append(_alert("salt", f"Today's salt is high: about {sodium:.0f} mg sodium (limit 2000 mg)"))
    if sugar > DAY_SUGAR_G:
        alerts.append(_alert("sugar", f"Today's sugar is high: about {sugar:.0f} g (limit 50 g)"))
    if target_kcal and kcal > target_kcal * DAY_ENERGY:
        alerts.append(_alert("energy", f"Today's energy is well above your target: about {kcal:.0f} of {target_kcal:.0f} kcal"))
    return alerts

"""Diet compatibility: `jain ⊂ veg ⊂ egg ⊂ non_veg`; `vegan` is strict.

A food carries one `diet_type`. A Jain user may also eat a `veg`/`vegan` food
when its ingredient list is known and contains nothing Jain diets exclude
(root vegetables, onion, garlic, mushrooms...). Unknown ingredients are never
assumed Jain-safe.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

FOOD_DIETS_ALLOWED: dict[str, frozenset[str]] = {
    "non_veg": frozenset({"non_veg", "egg", "veg", "vegan", "jain"}),
    "egg": frozenset({"egg", "veg", "vegan", "jain"}),
    "veg": frozenset({"veg", "vegan", "jain"}),
    "vegan": frozenset({"vegan"}),
    "jain": frozenset({"jain"}),
}

JAIN_EXCLUDED_TERMS = (
    "onion",
    "garlic",
    "potato",
    "aloo",
    "carrot",
    "beetroot",
    "radish",
    "ginger",
    "mushroom",
    "sweet potato",
    "yam",
    "arbi",
    "turnip",
    "spring onion",
    "leek",
    "shallot",
    "pav bhaji",
    "honey",
)
_JAIN_PATTERN = re.compile(r"\b(" + "|".join(re.escape(t) for t in JAIN_EXCLUDED_TERMS) + r")s?\b", re.IGNORECASE)


def sql_diet_candidates(user_diet: str | None) -> frozenset[str] | None:
    """Food diet types worth fetching from the database for this user (None = no filter)."""
    if user_diet is None or user_diet == "non_veg":
        return None
    if user_diet == "jain":
        return frozenset({"jain", "veg", "vegan"})
    return FOOD_DIETS_ALLOWED[user_diet]


def is_jain_friendly(food_diet: str, ingredient_names: Iterable[str]) -> bool:
    if food_diet == "jain":
        return True
    if food_diet not in ("veg", "vegan"):
        return False
    names = [n for n in ingredient_names if n and n.strip()]
    if not names:
        return False
    return not any(_JAIN_PATTERN.search(n) for n in names)


def diet_allows(user_diet: str | None, food_diet: str, ingredient_names: Iterable[str] = ()) -> bool:
    if user_diet is None:
        return True
    if user_diet == "jain":
        return is_jain_friendly(food_diet, ingredient_names)
    return food_diet in FOOD_DIETS_ALLOWED[user_diet]

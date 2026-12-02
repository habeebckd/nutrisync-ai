"""Seed recipes built only from seed catalogue foods.

Nutrition is never stored here: it is calculated from the ingredients, so a
recipe's confidence can never be better than that of its ingredients.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SeedRecipe:
    title: str
    cuisine: str
    diet_type: str
    servings: int
    prep: int
    cook: int
    meal_periods: tuple[str, ...]
    equipment: tuple[str, ...]
    ingredients: tuple[tuple[str, float], ...]  # (food slug, grams for the whole recipe)
    steps: tuple[str, ...]


MAIN = ("lunch", "dinner")
MORNING = ("breakfast",)

RECIPES: list[SeedRecipe] = [
    SeedRecipe(
        "Home-style toor dal", "north_indian", "veg", 4, 10, 25, MAIN, ("pressure cooker", "small pan"),
        (("toor-dal-raw", 160), ("tomato", 120), ("onion", 80), ("ghee", 15), ("salt", 6)),
        ("Rinse the dal and pressure cook with water and salt until soft.",
         "Fry the onion and tomato in ghee until soft.", "Stir into the dal and simmer for 5 minutes."),
    ),
    SeedRecipe(
        "Moong dal khichdi", "pan_indian", "veg", 3, 10, 25, MAIN, ("pressure cooker",),
        (("rice-raw-white", 120), ("moong-dal-raw", 90), ("ghee", 12), ("salt", 5)),
        ("Rinse the rice and dal.", "Pressure cook with water and salt until soft.", "Stir in the ghee and serve hot."),
    ),
    SeedRecipe(
        "Jain moong dal with spinach", "gujarati", "vegan", 3, 10, 20, MAIN, ("saucepan",),
        (("moong-dal-raw", 130), ("spinach", 150), ("tomato", 90), ("sunflower-oil", 10), ("salt", 5)),
        ("Boil the dal with salt until soft.", "Cook the spinach and tomato in oil.", "Combine and simmer."),
    ),
    SeedRecipe(
        "Besan chilla", "north_indian", "vegan", 2, 10, 15, MORNING, ("flat pan",),
        (("besan-gram-flour", 120), ("onion", 60), ("tomato", 60), ("sunflower-oil", 12), ("salt", 3)),
        ("Mix the besan, vegetables, salt and water into a batter.", "Cook thin pancakes in a little oil."),
    ),
    SeedRecipe(
        "Vegetable upma", "south_indian", "vegan", 3, 10, 20, MORNING, ("deep pan",),
        (("semolina-rava", 150), ("onion", 70), ("green-peas", 60), ("sunflower-oil", 15), ("mustard-seeds", 3),
         ("salt", 4)),
        ("Dry roast the rava.", "Heat the oil, add mustard seeds, onion and peas.",
         "Add hot water and salt, then stir in the rava until thick."),
    ),
    SeedRecipe(
        "Banana oats porridge", "pan_indian", "veg", 2, 5, 10, MORNING, ("saucepan",),
        (("oats-rolled-dry", 80), ("milk-toned", 400), ("banana", 120), ("almonds", 15)),
        ("Simmer the oats in milk until thick.", "Top with sliced banana and chopped almonds."),
    ),
    SeedRecipe(
        "Aloo paratha at home", "north_indian", "veg", 3, 20, 20, MORNING, ("rolling pin", "flat pan"),
        (("whole-wheat-flour-atta", 200), ("potato", 250), ("ghee", 20), ("garam-masala", 3), ("salt", 4)),
        ("Knead the atta with water.", "Boil and mash the potato with the spices.",
         "Fill, roll and cook each paratha with ghee."),
    ),
    SeedRecipe(
        "Aloo matar", "north_indian", "vegan", 3, 10, 25, MAIN, ("deep pan",),
        (("potato", 300), ("green-peas", 150), ("tomato", 150), ("onion", 80), ("sunflower-oil", 15),
         ("garam-masala", 3), ("salt", 5)),
        ("Fry the onion and tomato in oil.", "Add potato, peas, spices and water.", "Cover and cook until soft."),
    ),
    SeedRecipe(
        "Palak paneer at home", "north_indian", "veg", 3, 15, 20, MAIN, ("deep pan", "blender"),
        (("spinach", 400), ("paneer", 200), ("onion", 80), ("tomato", 80), ("sunflower-oil", 15),
         ("garam-masala", 3), ("salt", 5)),
        ("Blanch and blend the spinach.", "Fry the onion, tomato and spices.", "Add spinach and paneer; simmer."),
    ),
    SeedRecipe(
        "Tofu bhurji", "indian_fusion", "vegan", 2, 10, 12, ("breakfast", "dinner"), ("pan",),
        (("tofu", 250), ("onion", 70), ("tomato", 80), ("sunflower-oil", 10), ("salt", 3)),
        ("Crumble the tofu.", "Fry the onion and tomato.", "Add the tofu and salt; cook for 5 minutes."),
    ),
    SeedRecipe(
        "Soya matar curry", "north_indian", "vegan", 3, 15, 20, MAIN, ("deep pan",),
        (("soya-chunks-dry", 90), ("green-peas", 120), ("tomato", 150), ("onion", 80), ("sunflower-oil", 15),
         ("garam-masala", 3), ("salt", 5)),
        ("Soak the soya chunks in hot water and squeeze dry.", "Fry the onion, tomato and spices.",
         "Add soya, peas and water; simmer for 10 minutes."),
    ),
    SeedRecipe(
        "Chicken curry at home", "north_indian", "non_veg", 4, 15, 35, MAIN, ("deep pan",),
        (("chicken-breast-raw", 500), ("onion", 150), ("tomato", 150), ("sunflower-oil", 20), ("garam-masala", 5),
         ("salt", 6)),
        ("Brown the onion in oil.", "Add tomato and spices.", "Add the chicken and cook through until no pink remains."),
    ),
    SeedRecipe(
        "Egg and spinach bhurji", "pan_indian", "egg", 2, 10, 10, ("breakfast", "dinner"), ("pan",),
        (("boiled-egg", 200), ("spinach", 120), ("onion", 60), ("sunflower-oil", 10), ("salt", 3)),
        ("Cook the onion and spinach in oil.", "Add chopped boiled egg and salt; toss for 2 minutes."),
    ),
    SeedRecipe(
        "Sprouts peanut chaat", "pan_indian", "vegan", 2, 10, 0, ("evening_snack", "mid_morning"), ("mixing bowl",),
        (("sprouts-salad", 200), ("peanuts", 30), ("tomato", 60), ("onion", 40), ("salt", 2)),
        ("Chop the vegetables.", "Toss everything together and serve."),
    ),
    SeedRecipe(
        "Banana curd smoothie", "pan_indian", "veg", 2, 5, 0, ("evening_snack", "mid_morning", "breakfast"),
        ("blender",),
        (("curd-plain", 250), ("banana", 200), ("almonds", 15)),
        ("Blend everything until smooth.", "Serve chilled."),
    ),
]  # fmt: skip

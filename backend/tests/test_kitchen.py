from __future__ import annotations

import uuid

import pytest

from app.models.food import Food
from app.models.recipe import Recipe
from app.seed.recipes import RECIPES
from app.services.recipes import recipe_foods, safety_item
from tests.conftest import API

MILK_ALLERGY = [{"allergen_code": "milk", "severity": "allergy"}]
WEEK = "2026-12-07"


def recipes(client, headers, **params):
    resp = client.get(f"{API}/recipes", headers=headers, params=params)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_seed_diets_match_ingredients(db, seeded) -> None:
    rank = {"vegan": 0, "jain": 1, "veg": 1, "egg": 2, "non_veg": 3}
    assert len(RECIPES) == 15
    for recipe in db.query(Recipe):
        foods = recipe_foods(db, recipe)
        assert max(rank[f.diet_type] for f in foods.values()) == rank[recipe.diet_type], recipe.title


def test_recipe_filters(client, auth_headers, seeded) -> None:
    assert len(recipes(client, auth_headers)) == 15
    assert {r["diet_type"] for r in recipes(client, auth_headers, diet_type="vegan")} == {"vegan"}
    assert all(r["total_minutes"] <= 15 for r in recipes(client, auth_headers, max_minutes=15))
    assert [r["title"] for r in recipes(client, auth_headers, q="KHICHDI")] == ["Moong dal khichdi"]
    jain = {r["title"] for r in recipes(client, auth_headers, diet_type="jain")}
    assert "Jain moong dal with spinach" in jain and "Aloo matar" not in jain


def test_scaling_and_calculated_nutrition(client, auth_headers, seeded, db) -> None:
    rid = recipes(client, auth_headers, q="khichdi")[0]["id"]
    base = client.get(f"{API}/recipes/{rid}", headers=auth_headers).json()
    double = client.get(f"{API}/recipes/{rid}", headers=auth_headers, params={"servings": 6}).json()
    assert base["servings"] == base["base_servings"] == 3 and double["servings"] == 6
    grams = {i["name"]: i["grams"] for i in base["ingredients"]}
    assert {i["name"]: i["grams"] for i in double["ingredients"]} == {k: v * 2 for k, v in grams.items()}
    assert double["nutrients_per_serving"] == base["nutrients_per_serving"]
    kcal = {f.name: f.kcal_100g for f in db.query(Food)}
    expected = sum(kcal[name] * g / 100 for name, g in grams.items()) / 3
    assert base["nutrients_per_serving"]["kcal"] == pytest.approx(expected, abs=0.06)
    assert base["confidence"] == "estimated"
    assert client.get(f"{API}/recipes/{rid}", headers=auth_headers, params={"servings": 0}).status_code == 422


def test_unknown_ingredient_makes_nutrient_unknown(client, auth_headers, seeded, db) -> None:
    db.query(Food).filter_by(slug="ghee").one().kcal_100g = None
    db.commit()
    recipe = recipes(client, auth_headers, q="khichdi")[0]
    assert recipe["nutrients_per_serving"]["kcal"] is None and recipe["confidence"] == "unknown"
    assert recipe["nutrients_per_serving"]["protein_g"] is not None


def test_recipe_safety_and_cook_recommendations(client, auth_headers, seeded) -> None:
    client.put(f"{API}/profile/allergies", headers=auth_headers, json=MILK_ALLERGY)
    by_title = {r["title"]: r for r in recipes(client, auth_headers)}
    assert by_title["Palak paneer at home"]["safety_verdict"] == "exclude"
    body = client.get(
        f"{API}/recommendations", headers=auth_headers, params={"mode": "cook", "meal_period": "lunch", "limit": 20}
    ).json()
    names = {i["name"] for i in body["items"]}
    assert "Aloo matar" in names and "Palak paneer at home" not in names
    assert all(i["mode"] == "cook" and i["recipe_id"] for i in body["items"])


def test_private_recipe_hidden(client, register, seeded, db) -> None:
    owner, other = register(), register()
    recipe = db.query(Recipe).first()
    recipe.is_public, recipe.owner_user_id = False, uuid.UUID(owner["user"]["id"])
    db.commit()
    url = f"{API}/recipes/{recipe.id}"
    assert client.get(url, headers=owner["headers"]).status_code == 200
    assert client.get(url, headers=other["headers"]).status_code == 404
    assert len(recipes(client, other["headers"])) == 14


def test_pantry_crud_and_filter(client, register, seeded) -> None:
    mine, other = register()["headers"], register()["headers"]
    assert recipes(client, mine, use_pantry=True) == []
    resp = client.post(f"{API}/pantry", headers=mine, json={"name": "Paneer", "quantity": 200, "unit": "g"})
    assert resp.status_code == 201 and resp.json()["food_id"]
    item = resp.json()
    assert [r["title"] for r in recipes(client, mine, use_pantry=True)] == ["Palak paneer at home"]
    detail = client.get(f"{API}/recipes/{recipes(client, mine, use_pantry=True)[0]['id']}", headers=mine).json()
    assert [i["name"] for i in detail["ingredients"] if i["in_pantry"]] == ["Paneer"]

    url = f"{API}/pantry/{item['id']}"
    assert client.patch(url, headers=other, json={"quantity": 1}).status_code == 404
    assert client.delete(url, headers=other).status_code == 404
    assert client.get(f"{API}/pantry", headers=other).json() == []
    assert client.patch(url, headers=mine, json={"expires_on": "2020-01-01"}).json()["quantity"] == 200
    assert recipes(client, mine, use_pantry=True) == []  # expired food does not count
    renamed = client.patch(url, headers=mine, json={"name": "Mystery jar"}).json()
    assert renamed["food_id"] is None
    assert client.patch(url, headers=mine, json={"name": None}).status_code == 422
    assert client.post(f"{API}/pantry", headers=mine, json={"quantity": 1}).status_code == 422
    assert client.delete(url, headers=mine).status_code == 204
    assert client.get(f"{API}/pantry", headers=mine).json() == []


def test_grocery_lists(client, register, seeded) -> None:
    mine, other = register()["headers"], register()["headers"]
    made = client.post(f"{API}/grocery-lists", headers=mine, json={"title": "Weekly", "items": [{"name": "Milk"}]})
    assert made.status_code == 201 and made.json()["items"][0]["checked"] is False
    rid = recipes(client, mine, q="khichdi")[0]["id"]
    url = f"{API}/grocery-lists/from-recipe/{rid}"
    plain = client.post(url, headers=mine).json()
    scaled = client.post(url, headers=mine, json={"servings": 6}).json()
    assert [i["quantity"] for i in scaled["items"]] == [i["quantity"] * 2 for i in plain["items"]]
    assert len(client.get(f"{API}/grocery-lists", headers=mine).json()) == 3

    item_url = f"{API}/grocery-lists/{plain['id']}/items/{plain['items'][0]['id']}"
    assert client.patch(item_url, headers=mine, json={"checked": True}).json()["checked"] is True
    assert client.patch(item_url, headers=mine, json={"checked": None}).status_code == 422
    assert client.patch(item_url, headers=other, json={"checked": False}).status_code == 404
    assert client.delete(item_url, headers=other).status_code == 404
    wrong_list = f"{API}/grocery-lists/{scaled['id']}/items/{plain['items'][0]['id']}"
    assert client.delete(wrong_list, headers=mine).status_code == 404
    assert client.delete(item_url, headers=mine).status_code == 204
    assert client.get(f"{API}/grocery-lists", headers=other).json() == []


def test_meal_plan(client, register, seeded, onboard) -> None:
    mine, other = register()["headers"], register()["headers"]
    onboard(mine)
    client.put(f"{API}/profile/allergies", headers=mine, json=MILK_ALLERGY)
    resp = client.post(f"{API}/meal-plans", headers=mine, json={"week_start": WEEK})
    assert resp.status_code == 201, resp.text
    plan = resp.json()
    assert plan["status"] == "draft" and len({i["date"] for i in plan["items"]}) == 7
    assert {"breakfast", "lunch", "dinner"} <= {i["meal_period"] for i in plan["items"]}
    names = {i["name"] for i in plan["items"]}
    assert not names & {"Palak paneer at home", "Dal makhani", "Chicken curry", "Onion", "Potato"}
    assert all(i["recipe_id"] or i["food_id"] for i in plan["items"])
    again = client.post(f"{API}/meal-plans", headers=mine, json={"week_start": WEEK}).json()
    listed = client.get(f"{API}/meal-plans", headers=mine, params={"week_start": WEEK}).json()
    assert [p["id"] for p in listed] == [again["id"]]  # replaced, not duplicated
    assert [i["name"] for i in again["items"]] == [i["name"] for i in plan["items"]]
    assert client.get(f"{API}/meal-plans", headers=other).json() == []


def test_meal_plan_supervision_and_no_cooking(client, auth_headers, seeded, onboard) -> None:
    client.put(f"{API}/profile/health", headers=auth_headers, json={"consent": True, "eating_disorder_history": True})
    onboard(auth_headers, can_cook=False)
    plan = client.post(f"{API}/meal-plans", headers=auth_headers, json={"week_start": WEEK}).json()
    assert any("doctor or dietitian" in n for n in plan["notes"])
    assert plan["items"] and all(i["recipe_id"] is None for i in plan["items"])


def test_safety_item_merges_allergens(db, seeded) -> None:
    recipe = db.query(Recipe).filter_by(slug="banana-oats-porridge").one()
    codes = dict(safety_item(recipe, recipe_foods(db, recipe)).allergens)
    assert codes["milk"] == codes["tree_nut"] == "contains" and "wheat_gluten" in codes

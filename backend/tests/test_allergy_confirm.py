from __future__ import annotations

import pytest

from app.models.logs import FoodLog
from tests.conftest import API, food_id

CODE = "ALLERGY_CONFIRMATION_REQUIRED"
ACK = {"acknowledge_allergens": "true"}


@pytest.fixture
def allergic(client, register, onboard, seeded):
    headers = register()["headers"]
    onboard(headers)
    client.put(f"{API}/profile/allergies", headers=headers, json=[{"allergen_code": "milk", "severity": "allergy"}])
    return headers


def _body(client, headers, **extra):
    return {"food_id": food_id(client, headers, "paneer"), "quantity": 100, "unit": "g", "meal_period": "lunch", **extra}


def test_create_needs_confirmation_then_saves(client, allergic, db) -> None:
    body = _body(client, allergic)
    resp = client.post(f"{API}/logs", headers=allergic, json=body)
    assert resp.status_code == 409 and resp.json()["error"]["code"] == CODE
    assert "milk/dairy" in resp.json()["error"]["details"]["reasons"][0]
    assert db.query(FoodLog).count() == 0
    assert client.post(f"{API}/logs", headers=allergic, params=ACK, json=body).status_code == 201


def test_custom_name_is_checked(client, allergic) -> None:
    body = {"custom_name": "Homemade paneer roll", "custom_nutrients": {"kcal": 300}, "quantity": 1, "unit": "piece"}
    assert client.post(f"{API}/logs", headers=allergic, json=body).status_code == 409


@pytest.mark.parametrize("via", ["confirm", "patch"])
def test_drafts_are_checked_when_confirmed(client, allergic, via) -> None:
    log = client.post(f"{API}/logs", headers=allergic, json=_body(client, allergic, status="draft")).json()

    def call(params=None):
        if via == "confirm":
            return client.post(f"{API}/logs/{log['id']}/confirm", headers=allergic, params=params)
        return client.patch(f"{API}/logs/{log['id']}", headers=allergic, params=params, json={"status": "confirmed"})

    assert call().json()["error"]["code"] == CODE
    assert call(ACK).json()["status"] == "confirmed"


def test_repeat_is_checked(client, allergic) -> None:
    log = client.post(f"{API}/logs", headers=allergic, params=ACK, json=_body(client, allergic)).json()
    body = {"source_date": log["local_date"], "meal_period": "lunch"}
    assert client.post(f"{API}/logs/repeat", headers=allergic, json=body).status_code == 409
    assert len(client.post(f"{API}/logs/repeat", headers=allergic, params=ACK, json=body).json()) == 1


def test_diet_conflict_does_not_ask(client, auth_headers, onboard, seeded) -> None:
    onboard(auth_headers, diet_type="vegan")
    assert client.post(f"{API}/logs", headers=auth_headers, json=_body(client, auth_headers)).status_code == 201


def test_recipe_log_counts_as_home(client, auth_headers, onboard, seeded) -> None:
    onboard(auth_headers)
    recipe = client.get(f"{API}/recipes", headers=auth_headers).json()[0]
    resp = client.post(f"{API}/recipes/{recipe['id']}/log", headers=auth_headers, json={"servings": 2})
    assert resp.status_code == 201, resp.text
    log = resp.json()
    assert log["source"] == "recipe" and log["serving_label"] == "serving"
    assert log["confidence"] == recipe["confidence"]
    assert log["nutrients"]["kcal"] == pytest.approx(recipe["nutrients_per_serving"]["kcal"] * 2, abs=0.2)
    assert client.get(f"{API}/analytics/summary", headers=auth_headers).json()["home_vs_ordered"]["home"] == 1


def test_recipe_with_allergen_asks(client, allergic) -> None:
    recipes = client.get(f"{API}/recipes", headers=allergic).json()
    bad = next(r for r in recipes if any("Contains milk" in n for n in r["safety_notes"]))
    url = f"{API}/recipes/{bad['id']}/log"
    assert client.post(url, headers=allergic, json={}).status_code == 409
    assert client.post(url, headers=allergic, params=ACK, json={}).status_code == 201

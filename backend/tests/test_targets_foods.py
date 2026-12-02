from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.food import Food
from app.seed.catalogue import FOODS
from app.seed.loader import seed_all
from tests.conftest import API, food_id


def test_complete_onboarding_requires_fields(client: TestClient, auth_headers) -> None:
    resp = client.post(f"{API}/profile/complete-onboarding", headers=auth_headers)
    assert resp.status_code == 422
    missing = resp.json()["error"]["details"]["missing_fields"]
    assert "birth_date" in missing and "diet_type" in missing


def test_complete_onboarding_generates_v1(client: TestClient, auth_headers, onboard) -> None:
    body = onboard(auth_headers)
    assert body["profile"]["onboarding_completed"] is True
    target = body["target"]
    assert target["version"] == 1 and target["formula"] == "mifflin_st_jeor_v1"
    assert target["restricted"] is False and target["restriction_reason"] is None
    assert target["energy_kcal"] > 1000 and target["assumptions"]
    assert client.get(f"{API}/auth/me", headers=auth_headers).json()["onboarding_completed"] is True


def test_recalculate_history_and_professional_precedence(client: TestClient, auth_headers, onboard) -> None:
    onboard(auth_headers)
    client.patch(f"{API}/profile", headers=auth_headers, json={"weight_kg": 70})
    re = client.post(f"{API}/targets/recalculate", headers=auth_headers)
    assert re.status_code == 201 and re.json()["version"] == 2
    pro = client.post(
        f"{API}/targets/professional",
        headers=auth_headers,
        json={"energy_kcal": 1800, "protein_g": 80, "carbs_g": 220, "fat_g": 60, "fibre_g": 30, "water_ml": 2500,
              "note": "From dietitian"},
    )
    assert pro.status_code == 201 and pro.json()["formula"] == "professional"
    client.post(f"{API}/targets/recalculate", headers=auth_headers)
    current = client.get(f"{API}/targets/current", headers=auth_headers).json()
    assert current["formula"] == "professional" and current["energy_kcal"] == 1800
    history = client.get(f"{API}/targets/history", headers=auth_headers).json()
    assert [t["version"] for t in history] == [4, 3, 2, 1]


def test_supervised_user_gets_restricted_maintenance(client: TestClient, auth_headers, onboard) -> None:
    client.put(f"{API}/profile/health", headers=auth_headers, json={"consent": True, "is_pregnant": True})
    target = onboard(auth_headers, goal="lose_weight")["target"]
    assert target["restricted"] is True
    assert target["energy_kcal"] == round(target["tdee_kcal"] / 10) * 10
    assert "doctor or dietitian" in target["restriction_reason"]


def test_minor_restricted(client: TestClient, auth_headers, onboard) -> None:
    target = onboard(auth_headers, birth_date=f"{date.today().year - 16}-01-01", goal="lose_weight")["target"]
    assert target["restricted"] is True


def test_targets_current_404_before_onboarding(client: TestClient, auth_headers) -> None:
    assert client.get(f"{API}/targets/current", headers=auth_headers).status_code == 404


def test_seed_is_idempotent_and_estimated(db: Session) -> None:
    first = seed_all(db)
    second = seed_all(db)
    assert first["foods"] == second["foods"] == len(FOODS)
    assert second["allergen_synonyms"] == 0
    assert db.scalar(select(func.count(Food.id))) == len(FOODS)
    assert set(db.scalars(select(Food.confidence)).all()) == {"estimated"}
    assert set(db.scalars(select(Food.data_source)).all()) == {"nutrisync_seed_estimate"}


def test_food_search_by_alias_and_filters(client: TestClient, auth_headers, seeded) -> None:
    dahi = client.get(f"{API}/foods", headers=auth_headers, params={"q": "dahi"}).json()
    assert dahi["items"][0]["name"] == "Curd (plain)"
    chapati = client.get(f"{API}/foods", headers=auth_headers, params={"q": "chapati"}).json()
    assert chapati["items"][0]["name"] == "Roti (whole wheat)"
    assert chapati["items"][0]["default_serving"]["unit"] == "piece"

    veg = client.get(f"{API}/foods", headers=auth_headers, params={"diet_type": "veg", "page_size": 100}).json()
    assert all(i["diet_type"] in {"veg", "vegan", "jain"} for i in veg["items"])
    vegan = client.get(f"{API}/foods", headers=auth_headers, params={"diet_type": "vegan", "page_size": 100}).json()
    assert {i["diet_type"] for i in vegan["items"]} == {"vegan"}
    jain_names = {
        i["name"]
        for i in client.get(f"{API}/foods", headers=auth_headers, params={"diet_type": "jain", "page_size": 100}).json()[
            "items"
        ]
    }
    assert "Idli" in jain_names and "Poha" not in jain_names  # poha contains onion

    page = client.get(f"{API}/foods", headers=auth_headers, params={"category": "fruit", "page_size": 2}).json()
    assert page["page_size"] == 2 and len(page["items"]) == 2 and page["total"] >= 5


def test_food_detail(client: TestClient, auth_headers, seeded) -> None:
    fid = food_id(client, auth_headers, "paneer butter masala")
    detail = client.get(f"{API}/foods/{fid}", headers=auth_headers).json()
    assert detail["confidence"] == "estimated"
    assert {a["allergen_code"] for a in detail["allergens"]} >= {"milk", "tree_nut"}
    assert detail["ingredients"] and detail["servings"][0]["unit"] == "katori"
    assert detail["per_100g"]["kcal"] is not None
    missing = client.get(f"{API}/foods/00000000-0000-0000-0000-000000000000", headers=auth_headers)
    assert missing.status_code == 404

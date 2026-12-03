from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.food import Food
from tests.conftest import API, food_id


def _log(client: TestClient, headers, **body):
    resp = client.post(f"{API}/logs", headers=headers, json=body)
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_log_food_with_indian_serving(client: TestClient, auth_headers, seeded) -> None:
    roti = food_id(client, auth_headers, "roti")
    log = _log(client, auth_headers, food_id=roti, quantity=2, unit="piece", meal_period="lunch")
    assert log["grams"] == 80
    assert log["nutrients"]["kcal"] == pytest.approx(232)  # 290 kcal/100 g x 80 g
    assert log["confidence"] == "estimated" and log["data_source"] == "nutrisync_seed_estimate"
    assert log["serving_label"].startswith("1 roti")
    assert log["name"] == "Roti (whole wheat)"


def test_unknown_unit_rejected(client: TestClient, auth_headers, seeded) -> None:
    roti = food_id(client, auth_headers, "roti")
    resp = client.post(f"{API}/logs", headers=auth_headers, json={"food_id": roti, "quantity": 1, "unit": "glass"})
    assert resp.status_code == 422
    assert "piece" in resp.json()["error"]["details"]["available_units"]


def test_partial_consumption_and_custom_food(client: TestClient, auth_headers, seeded) -> None:
    dal = food_id(client, auth_headers, "dal tadka")
    half = _log(client, auth_headers, food_id=dal, quantity=1, unit="katori", consumed_fraction=0.5)
    assert half["nutrients"]["kcal"] == pytest.approx(78.8, abs=0.1)  # 105 x 1.5 x 0.5
    custom = _log(
        client,
        auth_headers,
        custom_name="Office canteen thali",
        custom_nutrients={"kcal": 700, "protein_g": 20, "carbs_g": None, "fat_g": 25, "fibre_g": None},
        quantity=1,
        unit="plate",
        consumed_fraction=0.5,
    )
    assert custom["nutrients"]["kcal"] == 350
    assert custom["nutrients"]["carbs_g"] is None
    assert custom["data_source"] == "user_entered"


def test_log_validation(client: TestClient, auth_headers) -> None:
    resp = client.post(f"{API}/logs", headers=auth_headers, json={"quantity": 1, "unit": "g"})
    assert resp.status_code == 422
    resp = client.post(
        f"{API}/logs", headers=auth_headers,
        json={"custom_name": "x", "custom_nutrients": {"kcal": 1}, "quantity": 1, "unit": "g", "consumed_fraction": 2},
    )
    assert resp.status_code == 422


def test_meal_period_autodetect_and_timezone_boundary(client: TestClient, auth_headers, seeded) -> None:
    idli = food_id(client, auth_headers, "idli")
    # 20:15 UTC on 1 Jan = 01:45 IST on 2 Jan: the local date is the 2nd; late_night window 22:00-02:00.
    log = _log(client, auth_headers, food_id=idli, quantity=2, unit="piece", consumed_at="2026-01-01T20:15:00Z")
    assert log["local_date"] == "2026-01-02"
    assert log["meal_period"] == "late_night"
    assert client.get(f"{API}/logs", headers=auth_headers, params={"date": "2026-01-02"}).json()[0]["id"] == log["id"]
    assert client.get(f"{API}/logs", headers=auth_headers, params={"date": "2026-01-01"}).json() == []

    breakfast = _log(client, auth_headers, food_id=idli, quantity=2, unit="piece", consumed_at="2026-01-02T08:30:00+05:30")
    assert breakfast["meal_period"] == "breakfast"


def test_timezone_change_moves_day_boundary(client: TestClient, auth_headers, seeded) -> None:
    client.patch(f"{API}/profile", headers=auth_headers, json={"timezone": "America/New_York"})
    idli = food_id(client, auth_headers, "idli")
    log = _log(client, auth_headers, food_id=idli, quantity=1, unit="piece", consumed_at="2026-01-02T03:00:00Z")
    assert log["local_date"] == "2026-01-01"  # 22:00 in New York


def test_ledger_recalculates_on_add_edit_delete(client: TestClient, auth_headers, seeded, onboard) -> None:
    target = onboard(auth_headers)["target"]
    rice = food_id(client, auth_headers, "plain rice")
    empty = client.get(f"{API}/ledger/today", headers=auth_headers).json()
    assert empty["consumed"]["kcal"] == 0 and empty["remaining"]["kcal"] == target["energy_kcal"]
    assert empty["logs_count"] == 0

    log = _log(client, auth_headers, food_id=rice, quantity=1, unit="katori")
    after_add = client.get(f"{API}/ledger/today", headers=auth_headers).json()
    assert after_add["consumed"]["kcal"] == pytest.approx(195)
    assert after_add["remaining"]["kcal"] == pytest.approx(target["energy_kcal"] - 195)
    assert after_add["percent"]["kcal"] == pytest.approx(round(195 / target["energy_kcal"] * 100, 1))
    assert after_add["uncertainty"]["estimated_share"] == 1.0
    assert after_add["current_meal_period"] in after_add["remaining_meal_periods"]

    client.patch(f"{API}/logs/{log['id']}", headers=auth_headers, json={"quantity": 2})
    after_edit = client.get(f"{API}/ledger/today", headers=auth_headers).json()
    assert after_edit["consumed"]["kcal"] == pytest.approx(390)

    assert client.delete(f"{API}/logs/{log['id']}", headers=auth_headers).status_code == 204
    after_delete = client.get(f"{API}/ledger/today", headers=auth_headers).json()
    assert after_delete["consumed"]["kcal"] == 0 and after_delete["logs_count"] == 0


def test_drafts_excluded_until_confirmed(client: TestClient, auth_headers, seeded, onboard) -> None:
    onboard(auth_headers)
    banana = food_id(client, auth_headers, "banana")
    draft = _log(client, auth_headers, food_id=banana, quantity=1, unit="piece", status="draft")
    assert client.get(f"{API}/ledger/today", headers=auth_headers).json()["logs_count"] == 0
    confirmed = client.post(f"{API}/logs/{draft['id']}/confirm", headers=auth_headers)
    assert confirmed.status_code == 200 and confirmed.json()["status"] == "confirmed"
    assert client.get(f"{API}/ledger/today", headers=auth_headers).json()["logs_count"] == 1


def test_snapshot_protects_history_from_catalogue_edits(
    client: TestClient, auth_headers, seeded, db: Session
) -> None:
    roti = food_id(client, auth_headers, "roti")
    log = _log(client, auth_headers, food_id=roti, quantity=1, unit="piece")
    food = db.get(Food, __import__("uuid").UUID(roti))
    assert food is not None
    food.kcal_100g = 1000
    db.commit()
    edited = client.patch(f"{API}/logs/{log['id']}", headers=auth_headers, json={"consumed_fraction": 1.0}).json()
    assert edited["nutrients"]["kcal"] == pytest.approx(116)  # still uses the snapshot


def test_over_target_guidance_is_neutral(client: TestClient, auth_headers, onboard) -> None:
    onboard(auth_headers)
    _log(client, auth_headers, custom_name="Wedding feast", custom_nutrients={"kcal": 4000}, quantity=1, unit="plate")
    ledger = client.get(f"{API}/ledger/today", headers=auth_headers).json()
    assert ledger["remaining"]["kcal"] == 0
    text = " ".join(ledger["guidance"]).lower()
    assert "reached today's estimated energy target" in text
    for banned in ("skip", "burn", "exercise", "fast"):
        assert banned not in text
    assert ledger["uncertainty"]["unknown_items"] == 1  # protein etc. unknown


def test_repeat_copies_confirmed_logs(client: TestClient, auth_headers, seeded) -> None:
    poha = food_id(client, auth_headers, "poha")
    yesterday = datetime.now(UTC) - timedelta(days=1)
    src = _log(client, auth_headers, food_id=poha, quantity=1, unit="plate", meal_period="breakfast",
               consumed_at=yesterday.isoformat())["local_date"]
    _log(client, auth_headers, food_id=poha, quantity=1, unit="plate", meal_period="breakfast",
         consumed_at=yesterday.isoformat(), status="draft")
    resp = client.post(f"{API}/logs/repeat", headers=auth_headers, json={"source_date": src, "meal_period": "breakfast"})
    assert resp.status_code == 201
    copies = resp.json()
    assert len(copies) == 1 and copies[0]["status"] == "confirmed"


def test_logs_are_owner_scoped(client: TestClient, register, seeded) -> None:
    alice, bob = register()["headers"], register()["headers"]
    log = _log(client, alice, custom_name="x", custom_nutrients={"kcal": 10}, quantity=1, unit="g")
    assert client.patch(f"{API}/logs/{log['id']}", headers=bob, json={"quantity": 3}).status_code == 404
    assert client.delete(f"{API}/logs/{log['id']}", headers=bob).status_code == 404
    assert client.post(f"{API}/logs/{log['id']}/confirm", headers=bob).status_code == 404
    assert client.get(f"{API}/logs", headers=bob).json() == []


def test_water_and_body_metrics(client: TestClient, register, onboard) -> None:
    user = register()["headers"]
    other = register()["headers"]
    onboard(user)
    first = client.post(f"{API}/water", headers=user, json={"amount_ml": 250})
    assert first.status_code == 201
    client.post(f"{API}/water", headers=user, json={"amount_ml": 500})
    day = client.get(f"{API}/water", headers=user).json()
    assert day["total_ml"] == 750 and day["target_ml"] == 2100 and len(day["items"]) == 2
    assert client.get(f"{API}/ledger/today", headers=user).json()["water_ml"] == 750
    assert client.delete(f"{API}/water/{first.json()['id']}", headers=other).status_code == 404
    assert client.delete(f"{API}/water/{first.json()['id']}", headers=user).status_code == 204
    assert client.post(f"{API}/water", headers=user, json={"amount_ml": 0}).status_code == 422

    assert client.post(f"{API}/metrics/body", headers=user, json={}).status_code == 422
    m = client.post(f"{API}/metrics/body", headers=user, json={"weight_kg": 59.5, "steps": 8000})
    assert m.status_code == 201
    assert client.get(f"{API}/metrics/body", headers=user).json()[0]["weight_kg"] == 59.5
    assert client.get(f"{API}/metrics/body", headers=other).json() == []


def test_missed_main_meals_are_listed_after_their_time(client: TestClient, auth_headers, seeded, db: Session) -> None:
    from zoneinfo import ZoneInfo

    from app.models.user import User
    from app.services.ledger.daily import build_ledger
    from app.services.profile import ensure_profile

    user_id = client.get(f"{API}/auth/me", headers=auth_headers).json()["id"]
    user = next(u for u in db.query(User).all() if str(u.id) == user_id)
    zone = ZoneInfo(ensure_profile(db, user).timezone or "Asia/Kolkata")
    today = datetime.now(zone)

    def missed(hour: int) -> list[str]:
        return build_ledger(db, user, now=today.replace(hour=hour, minute=0)).missed_meal_periods

    assert missed(6) == []
    assert missed(17) == ["breakfast", "lunch"]
    _log(client, auth_headers, food_id=food_id(client, auth_headers, "roti"), quantity=1, unit="piece", meal_period="breakfast")
    db.expire_all()
    assert missed(17) == ["lunch"]
    yesterday = today.date() - timedelta(days=1)
    assert build_ledger(db, user, local_date=yesterday).missed_meal_periods == []

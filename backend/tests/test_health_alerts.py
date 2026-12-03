from __future__ import annotations

import pytest

from app.models.profile import HealthProfile
from app.models.user import User
from app.services.nutrition import health_alerts as ha
from tests.conftest import API, food_id


def log(client, headers, name, quantity, unit="g", **more):
    body = {"food_id": food_id(client, headers, name), "quantity": quantity, "unit": unit, **more}
    res = client.post(f"{API}/logs", headers=headers, json=body)
    assert res.status_code == 201, res.text
    return res.json()


def kinds(body):
    return [a["kind"] for a in body["health_alerts"]]


@pytest.mark.parametrize(
    ("name", "grams", "expected"),
    [
        ("chicken biryani", 350, ["salt", "fat"]),
        ("samosa", 60, ["fat"]),
        ("gulab jamun", 100, ["sugar"]),
        ("sweet lassi", 250, ["sugar"]),
        ("idli", 100, []),
        ("banana", 300, []),
        ("almonds", 60, []),
        ("salt", 2, []),
    ],
)
def test_item_alerts(client, auth_headers, seeded, name, grams, expected) -> None:
    body = log(client, auth_headers, name, grams)
    assert kinds(body) == expected
    for alert in body["health_alerts"]:
        assert alert["issue"] and alert["risk"] and alert["tip"]


def test_only_the_part_eaten_counts_and_unknown_is_not_judged(client, auth_headers, seeded) -> None:
    assert kinds(log(client, auth_headers, "chicken biryani", 350, consumed_fraction=0.25)) == []
    res = client.post(
        f"{API}/logs",
        headers=auth_headers,
        json={"custom_name": "Amma's curry", "custom_nutrients": {}, "quantity": 1, "unit": "bowl", "place": "home"},
    )
    assert res.status_code == 201, res.text
    assert res.json()["place"] == "home" and res.json()["health_alerts"] == []


def test_day_alerts(client, auth_headers, seeded) -> None:
    for _ in range(2):
        log(client, auth_headers, "chicken biryani", 350)
    day = client.get(f"{API}/ledger/today", headers=auth_headers).json()
    assert "salt" in kinds(day) and "2000 mg" in day["health_alerts"][0]["issue"]


def test_not_shown_where_it_could_harm(client, auth_headers, seeded, db) -> None:
    user_id = client.get(f"{API}/auth/me", headers=auth_headers).json()["id"]
    user = next(u for u in db.query(User).all() if str(u.id) == user_id)
    db.merge(HealthProfile(user_id=user.id, eating_disorder_history=True))
    db.commit()
    assert ha.allowed_for(db, user.id) is False
    assert kinds(log(client, auth_headers, "chicken biryani", 350)) == []
    assert kinds(client.get(f"{API}/ledger/today", headers=auth_headers).json()) == []


def test_place_feeds_analytics_and_repeats(client, auth_headers, seeded) -> None:
    log(client, auth_headers, "idli", 2, "piece", place="home")
    bought = log(client, auth_headers, "samosa", 2, "piece", place="shop")
    assert bought["place"] == "shop"
    stats = client.get(f"{API}/analytics/summary", headers=auth_headers).json()["home_vs_ordered"]
    assert stats == {"home": 1, "ordered": 0, "other": 0, "bought": 1}
    res = client.patch(f"{API}/logs/{bought['id']}", headers=auth_headers, json={"quantity": 1})
    assert res.json()["place"] == "shop"
    bad = {"food_id": food_id(client, auth_headers, "idli"), "quantity": 1, "unit": "piece", "place": "moon"}
    assert client.post(f"{API}/logs", headers=auth_headers, json=bad).status_code == 422

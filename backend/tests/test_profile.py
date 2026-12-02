from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import API


def test_profile_defaults_and_patch(client: TestClient, auth_headers) -> None:
    resp = client.get(f"{API}/profile", headers=auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["timezone"] == "Asia/Kolkata"
    assert body["onboarding_completed"] is False
    assert body["height_cm"] is None

    patch = client.patch(
        f"{API}/profile",
        headers=auth_headers,
        json={
            "height_cm": 170,
            "weight_kg": 68.5,
            "diet_type": "veg",
            "cuisines": ["North Indian", "north indian", " South Indian "],
            "wake_time": "06:30",
            "onboarding_step": "body",
        },
    )
    assert patch.status_code == 200, patch.text
    body = patch.json()
    assert body["height_cm"] == 170
    assert body["cuisines"] == ["North Indian", "South Indian"]
    assert body["wake_time"] == "06:30"
    assert body["onboarding_step"] == "body"


def test_profile_validation(client: TestClient, auth_headers) -> None:
    for payload in (
        {"height_cm": 20},
        {"activity_level": "couch"},
        {"timezone": "Mars/Olympus"},
        {"birth_date": "2999-01-01"},
        {"unknown_field": 1},
    ):
        resp = client.patch(f"{API}/profile", headers=auth_headers, json=payload)
        assert resp.status_code == 422, payload
        assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


def test_meal_schedule_defaults_and_replace(client: TestClient, auth_headers) -> None:
    resp = client.get(f"{API}/profile/meal-schedule", headers=auth_headers)
    assert resp.status_code == 200
    windows = resp.json()
    assert [w["meal_period"] for w in windows][0] == "breakfast"
    assert len(windows) == 6

    night_shift = [
        {"meal_period": "breakfast", "start_time": "18:00", "end_time": "20:00", "enabled": True},
        {"meal_period": "lunch", "start_time": "23:30", "end_time": "01:30", "enabled": True},
        {"meal_period": "dinner", "start_time": "06:00", "end_time": "08:00", "enabled": True},
    ]
    put = client.put(f"{API}/profile/meal-schedule", headers=auth_headers, json=night_shift)
    assert put.status_code == 200, put.text
    assert {w["meal_period"]: w["start_time"] for w in put.json()} == {
        "breakfast": "18:00",
        "lunch": "23:30",
        "dinner": "06:00",
    }


def test_meal_schedule_rejects_overlap_duplicates_and_bad_time(client: TestClient, auth_headers) -> None:
    overlap = [
        {"meal_period": "lunch", "start_time": "23:00", "end_time": "02:00", "enabled": True},
        {"meal_period": "dinner", "start_time": "01:00", "end_time": "03:00", "enabled": True},
    ]
    assert client.put(f"{API}/profile/meal-schedule", headers=auth_headers, json=overlap).status_code == 422
    dup = [
        {"meal_period": "lunch", "start_time": "12:00", "end_time": "13:00", "enabled": True},
        {"meal_period": "lunch", "start_time": "14:00", "end_time": "15:00", "enabled": True},
    ]
    assert client.put(f"{API}/profile/meal-schedule", headers=auth_headers, json=dup).status_code == 422
    bad = [{"meal_period": "lunch", "start_time": "25:00", "end_time": "13:00", "enabled": True}]
    assert client.put(f"{API}/profile/meal-schedule", headers=auth_headers, json=bad).status_code == 422
    # Overlap is allowed when one of the windows is disabled.
    overlap[1]["enabled"] = False
    assert client.put(f"{API}/profile/meal-schedule", headers=auth_headers, json=overlap).status_code == 200


def test_allergies_replace_and_validation(client: TestClient, auth_headers) -> None:
    assert client.get(f"{API}/profile/allergies", headers=auth_headers).json() == []
    items = [
        {"allergen_code": "peanut", "severity": "allergy", "notes": "anaphylaxis"},
        {"allergen_code": "milk", "severity": "intolerance", "notes": None},
    ]
    resp = client.put(f"{API}/profile/allergies", headers=auth_headers, json=items)
    assert resp.status_code == 200
    assert [a["allergen_code"] for a in resp.json()] == ["milk", "peanut"]

    bad = client.put(f"{API}/profile/allergies", headers=auth_headers, json=[{"allergen_code": "gluten"}])
    assert bad.status_code == 422
    dup = client.put(
        f"{API}/profile/allergies", headers=auth_headers, json=[{"allergen_code": "egg"}, {"allergen_code": "egg"}]
    )
    assert dup.status_code == 422


def test_cross_user_isolation(client: TestClient, register) -> None:
    alice = register()["headers"]
    bob = register()["headers"]
    client.patch(f"{API}/profile", headers=alice, json={"city": "Pune"})
    client.put(f"{API}/profile/allergies", headers=alice, json=[{"allergen_code": "sesame"}])
    client.put(f"{API}/profile/health", headers=alice, json={"consent": True, "medications": "alice-secret-med"})

    assert client.get(f"{API}/profile", headers=bob).json()["city"] is None
    assert client.get(f"{API}/profile/allergies", headers=bob).json() == []
    bob_health = client.get(f"{API}/profile/health", headers=bob).json()
    assert bob_health["medications"] is None
    assert "alice-secret-med" not in client.get(f"{API}/profile/health", headers=bob).text


def test_unauthenticated_profile_access(client: TestClient) -> None:
    for path in ("/profile", "/profile/health", "/profile/allergies", "/profile/meal-schedule"):
        resp = client.get(f"{API}{path}")
        assert resp.status_code == 401
        assert resp.json()["error"]["code"] == "UNAUTHORIZED"

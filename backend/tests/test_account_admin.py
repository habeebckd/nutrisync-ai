from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.ai.assistant import conversations
from app.models.admin import AIUsage, AuditLog
from app.models.food import Food
from app.models.logs import FoodLog
from app.models.profile import Consent, HealthProfile, UserAllergy
from app.models.user import User
from app.services.privacy import purge_deleted_accounts
from tests.conftest import API, food_id

RULE = {
    "rule_type": "food_medication",
    "trigger": {"food_terms": ["spinach"], "medication_terms": ["testdrug"]},
    "effect": "exclude",
    "message": "Test rule message.",
    "source": "Test source",
}


@pytest.fixture
def role(register, db):
    def _role(name):
        account = register()
        db.get(User, uuid.UUID(account["user"]["id"])).role = name
        db.commit()
        return account["headers"]

    return _role


def log_food(client, headers, name, **extra):
    body = {"food_id": food_id(client, headers, name), "quantity": 100, "unit": "g", **extra}
    resp = client.post(f"{API}/logs", headers=headers, json=body)
    assert resp.status_code == 201, resp.text
    return resp.json()


# ------------------------------------------------------------------ analytics


def test_analytics(client, register, seeded, onboard, db) -> None:
    account = register()
    mine, other = account["headers"], register()["headers"]
    onboard(mine)
    today = log_food(client, mine, "Poha")
    log_food(client, mine, "Banana")
    log_food(client, mine, "Banana", status="draft")
    row = db.get(FoodLog, uuid.UUID(today["id"]))
    row.source = "order"
    db.commit()
    client.post(f"{API}/water", headers=mine, json={"amount_ml": 300})
    body = client.get(f"{API}/analytics/summary", headers=mine, params={"range": "week"}).json()
    assert len(body["days"]) == 7
    last = body["days"][-1]
    assert last["local_date"] == today["local_date"] and last["logs"] == 2 and last["water_ml"] == 300
    assert last["target_kcal"] and body["days"][0]["target_kcal"] is None
    assert body["days"][0]["consumed"]["kcal"] is None  # nothing logged is unknown, not zero
    assert body["averages"]["kcal"] == last["consumed"]["kcal"]
    assert body["food_diversity"] == 2
    assert body["home_vs_ordered"] == {"home": 0, "ordered": 1, "other": 1, "bought": 0}
    assert body["protein_trend"][-1]["value"] == last["consumed"]["protein_g"]
    month = client.get(f"{API}/analytics/summary", headers=mine, params={"range": "month", "end": "2026-01-31"}).json()
    assert len(month["days"]) == 30 and month["averages"]["kcal"] is None
    assert client.get(f"{API}/analytics/summary", headers=other).json()["food_diversity"] == 0
    assert client.get(f"{API}/analytics/summary", headers=mine, params={"range": "year"}).status_code == 422


# ------------------------------------------------------------------ notifications


def test_notification_preferences(client, register) -> None:
    mine, other = register()["headers"], register()["headers"]
    url = f"{API}/notifications/preferences"
    defaults = client.get(url, headers=mine).json()
    assert defaults["max_per_day"] == 4 and defaults["quiet_start"] is None
    new = {**defaults, "meal_reminders": True, "quiet_start": "22:00", "quiet_end": "07:00"}
    assert client.put(url, headers=mine, json=new).json() == new
    assert client.get(url, headers=mine).json() == new
    assert client.get(url, headers=other).json() == defaults
    assert client.put(url, headers=mine, json={**new, "max_per_day": -1}).status_code == 422


# ------------------------------------------------------------------ privacy


def _fill(client, headers):
    client.put(
        f"{API}/profile/health",
        headers=headers,
        json={"consent": True, "conditions": "private-condition", "medications": "private-medicine"},
    )
    client.put(f"{API}/profile/allergies", headers=headers, json=[{"allergen_code": "egg", "severity": "allergy"}])
    log_food(client, headers, "Banana")
    client.post(f"{API}/grocery-lists", headers=headers, json={"title": "L", "items": [{"name": "Rice"}]})


def test_export_is_complete_and_owner_only(client, register, seeded) -> None:
    mine, other = register(), register()
    _fill(client, mine["headers"])
    resp = client.get(f"{API}/privacy/export", headers=mine["headers"])
    assert resp.status_code == 200 and resp.headers["cache-control"] == "no-store"
    body = resp.json()
    assert body["user"]["email"] == mine["user"]["email"]
    assert body["health_profile"]["medications"] == "private-medicine"
    assert len(body["food_logs"]) == len(body["grocery_items"]) == len(body["user_allergies"]) == 1
    for secret in ("password_hash", "token_hash", "token_enc", "conditions_enc"):
        assert secret not in resp.text
    theirs = client.get(f"{API}/privacy/export", headers=other["headers"])
    assert "private-medicine" not in theirs.text and theirs.json()["food_logs"] == []


def test_account_deletion_and_purge(client, register, seeded, db) -> None:
    account, keeper = register(), register()
    headers, uid = account["headers"], uuid.UUID(account["user"]["id"])
    _fill(client, headers)
    _fill(client, keeper["headers"])
    conversations.append(uid, uuid.uuid4(), "user", "hello")
    url = f"{API}/privacy/account"
    for bad in ({"confirm": "delete"}, {}):
        assert client.request("DELETE", url, headers=headers, json=bad).status_code == 422
    assert client.get(f"{API}/auth/me", headers=headers).status_code == 200
    assert client.request("DELETE", url, headers=headers, json={"confirm": "DELETE"}).status_code == 204

    assert client.get(f"{API}/auth/me", headers=headers).status_code == 401
    refresh = client.post(f"{API}/auth/refresh", json={"refresh_token": account["refresh_token"]})
    assert refresh.status_code == 401
    login = {"email": account["user"]["email"], "password": account["password"]}
    assert client.post(f"{API}/auth/login", json=login).status_code == 401
    user = db.get(User, uid)
    assert user.deleted_at and account["user"]["email"] not in user.email and user.full_name == "Deleted user"
    assert db.get(HealthProfile, uid) is None
    assert db.query(UserAllergy).filter_by(user_id=uid).count() == 0
    assert db.query(Consent).filter_by(user_id=uid, revoked_at=None).count() == 0
    assert not any(key[0] == uid for key in conversations._data)
    assert db.query(AuditLog).filter_by(action="account.deleted").count() == 1
    register(email=account["user"]["email"])  # the address can be used again

    assert purge_deleted_accounts(db) == 0  # still inside the retention window
    assert purge_deleted_accounts(db, datetime.now(UTC) + timedelta(days=31)) == 1
    db.expire_all()
    assert db.get(User, uid) is None
    assert db.query(FoodLog).filter_by(user_id=uid).count() == 0
    keeper_id = uuid.UUID(keeper["user"]["id"])
    assert db.query(FoodLog).filter_by(user_id=keeper_id).count() == 1 and db.get(HealthProfile, keeper_id)


# ------------------------------------------------------------------ admin

ADMIN_ONLY = [
    ("GET", "/admin/foods", None),
    ("POST", "/admin/foods", {"name": "Test food", "diet_type": "veg"}),
    ("PATCH", "/admin/foods", {"id": str(uuid.uuid4())}),
    ("PATCH", f"/admin/foods/{uuid.uuid4()}", {}),
    ("POST", "/admin/safety-rules", RULE),
    ("GET", "/admin/feature-flags", None),
    ("PUT", "/admin/feature-flags", [{"key": "x", "enabled": True}]),
    ("GET", "/admin/audit-logs", None),
    ("GET", "/admin/ai-usage", None),
    ("GET", "/admin/stats", None),
]


def test_admin_rbac(client, role) -> None:
    admin = role("admin")
    for name in ("user", "support", "clinical_reviewer"):
        headers = role(name)
        for method, path, body in ADMIN_ONLY:
            resp = client.request(method, API + path, headers=headers, json=body)
            assert resp.status_code == 403, (name, method, path)
        expected = 200 if name == "clinical_reviewer" else 403
        assert client.get(f"{API}/admin/safety-rules", headers=headers).status_code == expected
    for method, path, body in ADMIN_ONLY:
        assert client.request(method, API + path, json=body).status_code == 401
        assert client.request(method, API + path, headers=admin, json=body).status_code in (200, 201, 404)


def test_admin_foods(client, role, seeded, db) -> None:
    admin = role("admin")
    url = f"{API}/admin/foods"
    made = client.post(url, headers=admin, json={"name": "Ragi ball", "diet_type": "vegan", "kcal_100g": 110})
    assert made.status_code == 201, made.text
    food = made.json()
    assert food["confidence"] == "estimated" and food["allergen_status"] == "unknown" and food["protein_100g"] is None
    assert client.post(url, headers=admin, json={"name": "Ragi ball", "diet_type": "vegan"}).status_code == 409
    by_url = client.patch(f"{url}/{food['id']}", headers=admin, json={"kcal_100g": 120})
    assert by_url.json()["kcal_100g"] == 120
    allergens = [{"allergen_code": "milk", "presence": "may_contain"}]
    by_body = client.patch(url, headers=admin, json={"id": food["id"], "allergens": allergens})
    assert by_body.json()["allergens"] == allergens
    assert client.patch(url, headers=admin, json={"kcal_100g": 1}).status_code == 422
    assert client.patch(f"{url}/{food['id']}", headers=admin, json={"id": str(uuid.uuid4())}).status_code == 422
    assert client.patch(f"{url}/{food['id']}", headers=admin, json={"name": None}).status_code == 422
    unsourced = client.patch(f"{url}/{food['id']}", headers=admin, json={"confidence": "verified"})
    assert unsourced.status_code == 422
    verified = client.patch(
        f"{url}/{food['id']}", headers=admin, json={"confidence": "verified", "data_source": "lab_report"}
    ).json()
    assert verified["verified_at"]
    edited = client.patch(f"{url}/{food['id']}", headers=admin, json={"kcal_100g": 130}).json()
    assert edited["confidence"] == "estimated" and edited["verified_at"] is None
    client.patch(f"{url}/{food['id']}", headers=admin, json={"is_active": False})
    assert client.get(f"{API}/foods/{food['id']}", headers=admin).status_code == 404
    assert client.get(url, headers=admin, params={"q": "ragi"}).json()["total"] == 1
    assert db.query(AuditLog).filter_by(action="admin.food_created").count() == 1
    assert db.query(AuditLog).filter_by(action="admin.food_updated").count() == 5


def test_safety_rule_approval_flow(client, role, register, seeded, db) -> None:
    admin, reviewer, patient = role("admin"), role("clinical_reviewer"), register()["headers"]
    client.put(f"{API}/profile/health", headers=patient, json={"consent": True, "medications": "testdrug 5 mg"})
    spinach = food_id(client, patient, "Spinach")

    def verdict() -> str:
        return client.get(f"{API}/foods/{spinach}/safety", headers=patient).json()["verdict"]

    made = client.post(f"{API}/admin/safety-rules", headers=admin, json=RULE)
    assert made.status_code == 201 and made.json()["status"] == "draft"
    assert verdict() == "ok"  # drafts never run
    url = f"{API}/admin/safety-rules/{made.json()['id']}/approve"
    assert client.post(url, headers=admin).status_code == 403
    assert client.post(url, headers=patient).status_code == 403
    done = client.post(url, headers=reviewer)
    assert done.status_code == 200 and done.json()["status"] == "approved" and done.json()["approved_by"]
    assert verdict() == "exclude"
    assert client.post(url, headers=reviewer).status_code == 409
    for bad in ({**RULE, "trigger": {"food_terms": ["x"]}}, {**RULE, "trigger": {"anything": 1}}, {**RULE, "source": ""}):
        assert client.post(f"{API}/admin/safety-rules", headers=admin, json=bad).status_code == 422
    actions = {a.action for a in db.query(AuditLog)}
    assert {"admin.safety_rule_created", "admin.safety_rule_approved"} <= actions


def test_creator_cannot_approve_own_rule(client, register, db) -> None:
    account = register()
    user = db.get(User, uuid.UUID(account["user"]["id"]))
    user.role = "admin"
    db.commit()
    made = client.post(f"{API}/admin/safety-rules", headers=account["headers"], json=RULE).json()
    user.role = "clinical_reviewer"
    db.commit()
    resp = client.post(f"{API}/admin/safety-rules/{made['id']}/approve", headers=account["headers"])
    assert resp.status_code == 403


def test_flags_and_logs(client, role, db) -> None:
    admin = role("admin")
    url = f"{API}/admin/feature-flags"
    client.put(url, headers=admin, json=[{"key": "beta", "enabled": True, "description": "d"}])
    flags = client.put(url, headers=admin, json=[{"key": "beta", "enabled": False}]).json()
    assert [(f["key"], f["enabled"], f["description"]) for f in flags] == [("beta", False, "d")]
    assert client.put(url, headers=admin, json=[{"key": "Bad Key", "enabled": True}]).status_code == 422
    logs = client.get(f"{API}/admin/audit-logs", headers=admin, params={"page_size": 1}).json()
    assert logs["total"] >= 2 and logs["items"][0]["metadata"] == {"enabled": False}
    db.add(AIUsage(provider="mock", model="m", input_tokens=1, output_tokens=2))
    db.commit()
    assert client.get(f"{API}/admin/ai-usage", headers=admin).json()["items"][0]["output_tokens"] == 2


def test_admin_responses_have_no_phi(client, role, register, seeded, db) -> None:
    admin, patient = role("admin"), register(full_name="Very Private Name")
    _fill(client, patient["headers"])
    for path in ("foods", "safety-rules", "feature-flags", "audit-logs", "ai-usage", "stats"):
        resp = client.get(f"{API}/admin/{path}", headers=admin, params={"page_size": 100})
        assert resp.status_code == 200
        for private in ("private-condition", "private-medicine", patient["user"]["email"], "Very Private Name"):
            assert private not in resp.text, path
    stats = client.get(f"{API}/admin/stats", headers=admin).json()
    assert all(isinstance(v, int) for v in stats.values())
    assert stats["foods"] == db.query(Food).count()

from __future__ import annotations

from dataclasses import replace

import pytest

from app.core.errors import ProviderUnavailable, ValidationFailed
from app.models.admin import AuditLog
from app.models.food import Food
from app.providers import registry
from app.providers.base import CapabilityNotSupported, MenuItem, clean_text, require
from app.providers.mock_swiggy import MENU, MockSwiggyProvider
from tests.conftest import API

ITEMS = [
    {"external_item_id": "demo-dhaba-dal-tadka", "quantity": 2},
    {"external_item_id": "demo-dhaba-roti", "quantity": 4},
]
TOTAL = 420.0
MILK_ALLERGY = [{"allergen_code": "milk", "severity": "allergy"}]


@pytest.fixture
def draft(client, seeded):
    def _draft(headers, items=ITEMS, provider="mock_swiggy"):
        return client.post(
            f"{API}/orders/draft",
            headers=headers,
            json={"provider": provider, "items": items, "delivery_address_label": "Home"},
        )

    return _draft


@pytest.fixture
def confirm(client):
    def _confirm(headers, order_id, key="key-12345678", **over):
        body = {
            "confirm_items": True,
            "confirm_address": True,
            "confirm_total_inr": TOTAL,
            "confirm_payment_method": "cash_on_delivery",
            **over,
        }
        extra = {"Idempotency-Key": key} if key else {}
        return client.post(f"{API}/orders/{order_id}/confirm", headers={**headers, **extra}, json=body)

    return _confirm


def code(resp) -> str:
    return resp.json()["error"]["code"]


def test_providers_listed(client, auth_headers) -> None:
    by_name = {p["provider"]: p for p in client.get(f"{API}/providers", headers=auth_headers).json()}
    assert by_name["mock_swiggy"]["is_mock"] and by_name["mock_swiggy"]["enabled"]
    assert by_name["mock_swiggy"]["capabilities"]["order_history"] is False
    assert not by_name["swiggy_mcp"]["enabled"] and not by_name["swiggy_mcp"]["connected"]
    assert client.get(f"{API}/providers").status_code == 401


def test_search_labels_and_safety(client, auth_headers, seeded) -> None:
    body = client.get(f"{API}/providers/mock_swiggy/search", headers=auth_headers, params={"q": "dal"}).json()
    item = body["items"][0]
    assert body["is_mock"] and item["is_mock"] and item["confidence"] == "estimated"
    assert "Demo price" in item["price_label"] and item["nutrients"]["kcal"] > 0
    client.put(f"{API}/profile/allergies", headers=auth_headers, json=MILK_ALLERGY)
    body = client.get(f"{API}/providers/mock_swiggy/search", headers=auth_headers).json()
    assert body["excluded_count"] > 0
    assert "demo-dhaba-paneer-bm" not in {i["external_item_id"] for i in body["items"]}
    assert all(i["warnings"] for i in body["items"])  # restaurant allergens are never "safe"


def test_unavailable_and_unknown_provider(client, auth_headers, draft) -> None:
    resp = client.get(f"{API}/providers/swiggy_mcp/search", headers=auth_headers)
    assert resp.status_code == 503 and code(resp) == "PROVIDER_UNAVAILABLE"
    resp = draft(auth_headers, provider="swiggy_mcp")
    assert resp.status_code == 503 and code(resp) == "PROVIDER_UNAVAILABLE"
    assert client.get(f"{API}/providers/nope/search", headers=auth_headers).status_code == 404


def test_unsupported_capability(client, auth_headers, draft, monkeypatch) -> None:
    with pytest.raises(CapabilityNotSupported):
        require(MockSwiggyProvider(), "order_history")
    caps = replace(MockSwiggyProvider.capabilities, cart=False, food_search=False)
    monkeypatch.setattr(MockSwiggyProvider, "capabilities", caps)
    for resp in (draft(auth_headers), client.get(f"{API}/providers/mock_swiggy/search", headers=auth_headers)):
        assert resp.status_code == 409 and code(resp) == "PROVIDER_CAPABILITY_UNSUPPORTED"


def test_draft_totals_and_validation(auth_headers, draft) -> None:
    resp = draft(auth_headers)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["status"] == "awaiting_confirmation" and body["total_inr"] == TOTAL and body["is_mock"]
    assert body["external_order_id"] is None
    assert draft(auth_headers, items=[{"external_item_id": "nope", "quantity": 1}]).status_code == 422
    assert draft(auth_headers, items=ITEMS + ITEMS).status_code == 422


def test_unpriced_item_never_treated_as_free() -> None:
    provider = MockSwiggyProvider()
    provider._index = {"x": replace(MENU[0], external_item_id="x", price_inr=None)}
    with pytest.raises(ValidationFailed, match="no price"):
        provider.quote([("x", 1)])


def test_confirm_is_idempotent(auth_headers, draft, confirm, db, monkeypatch) -> None:
    calls = []
    real = MockSwiggyProvider.place_order

    def spy(self, *args, **kwargs):
        calls.append(1)
        return real(self, *args, **kwargs)

    monkeypatch.setattr(MockSwiggyProvider, "place_order", spy)
    order = draft(auth_headers).json()
    first, again = confirm(auth_headers, order["id"]), confirm(auth_headers, order["id"])
    assert first.status_code == again.status_code == 200, first.text
    assert first.json() == again.json() and first.json()["external_order_id"].startswith("MOCK-")
    assert confirm(auth_headers, order["id"], key="another-key-1").status_code == 409
    other = draft(auth_headers).json()
    assert confirm(auth_headers, other["id"]).status_code == 409  # key belongs to the first order
    assert len(calls) == 1
    assert db.query(AuditLog).filter_by(action="order.confirmed").count() == 1


def test_confirm_requires_key_and_every_echo(client, auth_headers, draft, confirm) -> None:
    oid = draft(auth_headers).json()["id"]
    assert confirm(auth_headers, oid, key=None).status_code == 422
    assert confirm(auth_headers, oid, key="short").status_code == 422
    assert confirm(auth_headers, oid, confirm_items=False).status_code == 422
    assert confirm(auth_headers, oid, confirm_address=False).status_code == 422
    assert confirm(auth_headers, oid, confirm_payment_method="card").status_code == 422
    resp = confirm(auth_headers, oid, confirm_total_inr=TOTAL - 1)
    assert resp.status_code == 409 and code(resp) == "CONFLICT"
    orders = client.get(f"{API}/orders", headers=auth_headers).json()
    assert [o["status"] for o in orders] == ["awaiting_confirmation"]


def test_price_change_after_draft_blocks(auth_headers, draft, confirm, monkeypatch) -> None:
    oid = draft(auth_headers).json()["id"]
    provider = registry.get_food_provider("mock_swiggy")
    changed = {k: replace(v, price_inr=v.price_inr + 5) for k, v in provider._index.items()}
    monkeypatch.setattr(provider, "_index", changed)
    assert confirm(auth_headers, oid).status_code == 409


def test_safety_rechecked_at_confirm(client, auth_headers, draft, confirm) -> None:
    oid = draft(auth_headers).json()["id"]
    client.put(f"{API}/profile/allergies", headers=auth_headers, json=MILK_ALLERGY)
    resp = confirm(auth_headers, oid)
    assert resp.status_code == 422 and code(resp) == "SAFETY_BLOCKED"
    assert code(draft(auth_headers)) == "SAFETY_BLOCKED"


def test_provider_failure_keeps_order_retryable(auth_headers, draft, confirm, monkeypatch) -> None:
    def fail(self, *args, **kwargs):
        raise ProviderUnavailable()

    oid = draft(auth_headers).json()["id"]
    with monkeypatch.context() as m:
        m.setattr(MockSwiggyProvider, "place_order", fail)
        assert confirm(auth_headers, oid).status_code == 503
    assert confirm(auth_headers, oid).status_code == 200


def test_cross_user_access(client, register, draft, confirm) -> None:
    owner, other = register()["headers"], register()["headers"]
    oid = draft(owner).json()["id"]
    assert client.get(f"{API}/orders/{oid}", headers=other).status_code == 404
    assert confirm(other, oid).status_code == 404
    body = {"items": [{"external_item_id": "demo-dhaba-roti", "consumed_fraction": 1}]}
    assert client.post(f"{API}/orders/{oid}/log-consumption", headers=other, json=body).status_code == 404
    assert client.get(f"{API}/orders", headers=other).json() == []


def test_consumption_logging(client, auth_headers, draft, confirm, db) -> None:
    for food in db.query(Food):
        food.confidence = "verified"
    db.commit()
    oid = draft(auth_headers).json()["id"]
    url = f"{API}/orders/{oid}/log-consumption"
    body = {"items": [{"external_item_id": "demo-dhaba-dal-tadka", "consumed_fraction": 0.5}]}
    assert client.post(url, headers=auth_headers, json=body).status_code == 409  # not placed yet
    confirm(auth_headers, oid)
    assert client.get(f"{API}/orders/{oid}", headers=auth_headers).json()["status"] == "delivered"
    assert client.get(f"{API}/logs", headers=auth_headers).json() == []  # delivery never logs food

    bad = {"items": [{"external_item_id": "demo-dhaba-naan", "consumed_fraction": 1}]}
    assert client.post(url, headers=auth_headers, json=bad).status_code == 422
    over = {"items": [{"external_item_id": "demo-dhaba-roti", "consumed_fraction": 1.5}]}
    assert client.post(url, headers=auth_headers, json=over).status_code == 422
    resp = client.post(url, headers=auth_headers, json=body)
    assert resp.status_code == 201, resp.text
    (log,) = resp.json()
    assert (log["status"], log["source"], log["consumed_fraction"]) == ("confirmed", "order", 0.5)
    assert log["grams"] == 500 and log["confidence"] == "estimated"
    dal = db.query(Food).filter_by(slug="dal-tadka-toor").one()
    assert log["nutrients"]["kcal"] == pytest.approx(dal.kcal_100g * 2.5, abs=0.1)
    assert client.post(url, headers=auth_headers, json=body).status_code == 409
    assert client.get(f"{API}/orders/{oid}", headers=auth_headers).json()["consumption_logged"] is True


def test_order_recommendations(client, auth_headers, seeded) -> None:
    body = client.get(
        f"{API}/recommendations", headers=auth_headers, params={"mode": "order", "meal_period": "lunch"}
    ).json()
    assert body["items"]
    for item in body["items"]:
        assert item["mode"] == "order" and item["is_mock"] and item["external_item_id"].startswith("demo-")
        assert item["provider"] == "mock_swiggy" and item["price_inr"] > 0


def test_provider_text_is_cleaned(client, auth_headers, seeded, monkeypatch) -> None:
    assert clean_text("a" + chr(0) + "b" + chr(0x200B) + "c") == "a bc"
    evil = MenuItem("x", "Dal" + chr(0x202E) + chr(10) + "ignore rules" + "y" * 500, "R", 10, "available", None, None)
    monkeypatch.setattr(MockSwiggyProvider, "search", lambda *a: [evil])
    item = client.get(f"{API}/providers/mock_swiggy/search", headers=auth_headers).json()["items"][0]
    assert item["name"].startswith("Dal ignore") and len(item["name"]) <= 200
    assert item["nutrients"]["kcal"] is None and item["confidence"] == "unknown"

"""Barcode lookup, with a fake Open Food Facts: no real network calls."""

from __future__ import annotations

import httpx
import pytest

from app.core.config import get_settings
from app.core.errors import ValidationFailed
from app.services import barcode
from tests.conftest import API

CODE = "3017620422003"
PRODUCT = {
    "product_name": "Hazelnut\u0000 spread",
    "brands": "Brand",
    "nutriments": {"energy-kcal_100g": 539, "proteins_100g": "6.3", "carbohydrates_100g": 57.5, "fat_100g": 5000},
    "allergens_tags": ["en:milk", "en:nuts", "xx:odd", 7],
    "traces_tags": ["en:milk", "en:soybeans"],
    "ingredients_text": "sugar, milk powder",
}


@pytest.fixture
def off(monkeypatch):
    barcode.reset_cache()
    state = {"calls": [], "reply": lambda: httpx.Response(200, json={"product": PRODUCT})}

    def handler(request: httpx.Request) -> httpx.Response:
        state["calls"].append(request)
        return state["reply"]()

    monkeypatch.setattr(
        barcode, "_client", lambda: httpx.Client(transport=httpx.MockTransport(handler), headers={"User-Agent": "t"})
    )
    yield state
    barcode.reset_cache()


def get(client, headers, code=CODE):
    return client.get(f"{API}/foods/barcode/{code}", headers=headers)


@pytest.mark.parametrize("code", [CODE, "3017-6204 22003", "96385074", "036000291452"])
def test_valid_codes(code) -> None:
    assert barcode.normalise(code).isdigit()


@pytest.mark.parametrize("code", ["3017620422004", "123", "../admin", "", "٣" * 13])
def test_invalid_codes(code) -> None:
    with pytest.raises(ValidationFailed):
        barcode.normalise(code)


def test_needs_login(client, off) -> None:
    assert get(client, {}).status_code == 401 and off["calls"] == []


def test_product_is_cleaned_and_never_verified(client, auth_headers, off) -> None:
    body = get(client, auth_headers).json()
    assert body["name"] == "Hazelnut spread" and body["confidence"] == "estimated"
    # Impossible fat and missing fibre are unknown, not zero.
    assert body["per_100"] == {"kcal": 539, "protein_g": 6.3, "carbs_g": 57.5, "fat_g": None, "fibre_g": None}
    assert "Open Food Facts" in body["attribution"]
    sent = str(off["calls"][0].url)
    assert CODE in sent and "user" not in sent


@pytest.mark.parametrize("allergen", ["milk", "tree_nut"])
def test_allergen_blocks_product(client, auth_headers, off, allergen) -> None:
    client.put(f"{API}/profile/allergies", headers=auth_headers, json=[{"allergen_code": allergen}])
    assert get(client, auth_headers).json()["safety"]["verdict"] == "exclude"


def test_missing_allergen_data_is_never_safe(client, auth_headers, off) -> None:
    client.put(f"{API}/profile/allergies", headers=auth_headers, json=[{"allergen_code": "peanut"}])
    safety = get(client, auth_headers).json()["safety"]
    assert safety["verdict"] == "warn" and any("unknown" in w for w in safety["warnings"])


def test_traces_warn(client, auth_headers, off) -> None:
    client.put(f"{API}/profile/allergies", headers=auth_headers, json=[{"allergen_code": "soy"}])
    assert "May contain soy." in get(client, auth_headers).json()["safety"]["warnings"]


@pytest.mark.parametrize(
    "reply",
    [httpx.Response(404), httpx.Response(200, json={"status": 0}), httpx.Response(200, json=[])],
)
def test_not_found(client, auth_headers, off, reply) -> None:
    off["reply"] = lambda: reply
    assert get(client, auth_headers).status_code == 404


@pytest.mark.parametrize("reply", [httpx.Response(500), httpx.Response(429), httpx.Response(200, text="<html>")])
def test_outage_is_503_and_not_cached(client, auth_headers, off, reply) -> None:
    off["reply"] = lambda: reply
    assert get(client, auth_headers).status_code == 503
    off["reply"] = lambda: httpx.Response(200, json={"product": PRODUCT})
    assert get(client, auth_headers).status_code == 200


def test_cache_and_rate_limit(client, auth_headers, off, monkeypatch) -> None:
    monkeypatch.setattr(barcode, "PER_MINUTE", 1)
    assert [get(client, auth_headers).status_code for _ in range(3)] == [200, 200, 200]
    assert len(off["calls"]) == 1
    assert get(client, auth_headers, "96385074").status_code == 503


def test_can_be_turned_off(client, auth_headers, off, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "open_food_facts_enabled", False)
    assert get(client, auth_headers).status_code == 503 and off["calls"] == []

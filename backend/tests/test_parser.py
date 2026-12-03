from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.services.parser import parse_segment, singularise, split_segments
from tests.conftest import API


@pytest.mark.parametrize(
    ("text", "quantity", "unit", "food"),
    [
        ("2 rotis", 2, None, "rotis"),
        ("a bowl of dal", 1, "katori", "dal"),
        ("half katori rice", 0.5, "katori", "rice"),
        ("1 1/2 cups chai", 1.5, "cup", "chai"),
        ("200g paneer", 200, "g", "paneer"),
        ("two glasses of buttermilk", 2, "glass", "buttermilk"),
        ("½ plate poha", 0.5, "plate", "poha"),
        ("idli", 1, None, "idli"),
        ("cheera 10 gram", 10, "g", "cheera"),
        ("cheera 10g", 10, "g", "cheera"),
        ("roti 2", 2, None, "roti"),
        ("100 gram white rice (normal chore)", 100, "g", "white rice"),
        ("100 gram white rice (normal", 100, "g", "white rice normal"),
    ],
)
def test_parse_segment(text: str, quantity: float, unit: str | None, food: str) -> None:
    seg = parse_segment(text)
    assert seg.quantity == pytest.approx(quantity)
    assert seg.unit == unit
    assert seg.food_text == food


def test_split_and_singularise() -> None:
    assert split_segments("I had 2 rotis, dal and a glass of chaas") == ["2 rotis", "dal", "a glass of chaas"]
    assert singularise("rotis") == "roti" and singularise("idlis") == "idli" and singularise("glass") == "glass"


def test_parse_text_api_drafts_not_saved(client: TestClient, auth_headers, seeded) -> None:
    resp = client.post(
        f"{API}/logs/parse-text",
        headers=auth_headers,
        json={"text": "2 rotis and a bowl of dal, 1 glass buttermilk, unicorn stew"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    drafts = {d["name"]: d for d in body["drafts"]}
    assert drafts["Roti (whole wheat)"]["quantity"] == 2 and drafts["Roti (whole wheat)"]["unit"] == "piece"
    assert drafts["Roti (whole wheat)"]["grams"] == 80
    assert drafts["Dal tadka (toor)"]["unit"] == "katori"
    assert drafts["Buttermilk (chaas)"]["grams"] == 250
    assert all(d["status"] == "draft" for d in body["drafts"])
    assert body["unmatched"] == ["unicorn stew"]
    assert client.get(f"{API}/logs", headers=auth_headers).json() == []


def test_parse_text_unknown_unit_falls_back_with_warning(client: TestClient, auth_headers, seeded) -> None:
    body = client.post(f"{API}/logs/parse-text", headers=auth_headers, json={"text": "1 glass of roti"}).json()
    draft = body["drafts"][0]
    assert draft["unit"] == "piece" and any("not a known serving" in w for w in draft["warnings"])


def test_parse_text_includes_safety_warnings(client: TestClient, auth_headers, seeded) -> None:
    client.put(f"{API}/profile/allergies", headers=auth_headers, json=[{"allergen_code": "peanut"}])
    body = client.post(f"{API}/logs/parse-text", headers=auth_headers, json={"text": "1 plate poha"}).json()
    assert any("peanut" in w for w in body["drafts"][0]["warnings"])


def test_brackets_stay_with_their_food() -> None:
    assert split_segments("rice (white, and soft)\ncheera 10 gram") == ["rice (white, and soft)", "cheera 10 gram"]


def test_home_words_are_found(client: TestClient, auth_headers, seeded) -> None:
    text = "100 gram white rice (normal chore)\ncheera 10 gram"
    body = client.post(f"{API}/logs/parse-text", headers=auth_headers, json={"text": text}).json()
    assert body["unmatched"] == []
    assert [(d["name"], d["grams"]) for d in body["drafts"]] == [("Rice, cooked (white)", 100), ("Amaranth leaves (cheera)", 10)]
    assert any("normal chore" in w for w in body["drafts"][0]["warnings"])
    for word in ("choru", "meen curry", "thairu", "chaya", "chapathi"):
        assert client.post(f"{API}/logs/parse-text", headers=auth_headers, json={"text": word}).json()["drafts"], word
    unknown = client.post(f"{API}/logs/parse-text", headers=auth_headers, json={"text": "white unicorn"}).json()
    assert unknown["drafts"] == []

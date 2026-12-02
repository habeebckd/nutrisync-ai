from __future__ import annotations

import base64
import json

import pytest

from app.ai.providers import LLMResponse, Usage, get_provider
from app.models.admin import AIUsage
from app.models.logs import FoodLog
from tests.conftest import API

JPEG = base64.b64encode(b"\xff\xd8\xff" + b"0" * 50).decode()
URL = f"{API}/logs/parse-image"


class FakeVision:
    name, model = "anthropic", "claude-sonnet-5-5"

    def __init__(self, text: str, stop: str = "end_turn") -> None:
        self.text, self.stop, self.calls = text, stop, []

    def complete(self, *, system, messages, tools):
        self.calls.append((system, messages, tools))
        return LLMResponse([{"type": "text", "text": self.text}], self.stop, Usage(100, 20))


@pytest.fixture
def send(client, auth_headers, onboard, seeded):
    onboard(auth_headers)

    def _send(text='{"items": []}', stop="end_turn", **body):
        fake = FakeVision(text, stop)
        client.app.dependency_overrides[get_provider] = lambda: fake
        payload = {"image_base64": JPEG, "media_type": "image/jpeg", "kind": "meal", "consent": True, **body}
        return client.post(URL, headers=auth_headers, json=payload), fake

    return _send


def test_drafts_use_catalogue_nutrition_and_save_nothing(send, db) -> None:
    items = [{"name": "roti", "quantity": 2, "unit": "piece", "kcal": 9999}, {"name": "zzxqv", "quantity": 1}]
    resp, fake = send(json.dumps({"items": items}))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body["drafts"]) == 1 and body["unmatched"] == ["zzxqv"]
    draft = body["drafts"][0]
    assert draft["quantity"] == 2 and 0 < draft["nutrients"]["kcal"] < 1000
    assert any("photo" in w for w in draft["warnings"])
    assert db.query(FoodLog).count() == 0 and db.query(AIUsage).count() == 1
    assert fake.calls[0][2] == []


def test_receipt_tells_people_to_change_the_amount(send) -> None:
    resp, _ = send('{"items": [{"name": "roti", "quantity": 10, "unit": "piece"}]}', kind="receipt")
    assert any("bought" in w for w in resp.json()["drafts"][0]["warnings"])


def test_needs_consent_before_anything_is_sent(send) -> None:
    resp, fake = send(consent=False)
    assert resp.status_code == 403 and fake.calls == []


@pytest.mark.parametrize(
    "body",
    [
        {"image_base64": "not base64!"},
        {"image_base64": base64.b64encode(b"<html>").decode()},
        {"media_type": "image/png"},
        {"media_type": "image/svg+xml"},
        {"image_base64": base64.b64encode(b"\xff\xd8\xff" + b"0" * 3_000_001).decode()},
    ],
)
def test_bad_images_are_never_sent(send, body) -> None:
    resp, fake = send(**body)
    assert resp.status_code == 422 and fake.calls == []


@pytest.mark.parametrize("text", ["no json", '{"items": 3}', "{broken}"])
def test_bad_answers_are_refused(send, text) -> None:
    assert send(text)[0].status_code == 503


def test_refusal_and_bad_items(send) -> None:
    assert send(stop="refusal")[0].status_code == 503
    resp, _ = send('{"items": [{"name": "roti", "quantity": -1}, 5, {"name": ""}]}')
    assert resp.json() == {"drafts": [], "unmatched": []}


def test_off_by_default_and_needs_login(client, auth_headers) -> None:
    assert client.get(URL).status_code == 401
    assert client.get(URL, headers=auth_headers).json() == {"available": False}
    body = {"image_base64": JPEG, "media_type": "image/jpeg", "kind": "meal", "consent": True}
    assert client.post(URL, headers=auth_headers, json=body).status_code == 503

from __future__ import annotations

import base64
import os
from datetime import UTC, datetime, timedelta

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from app import worker
from app.core.config import get_settings
from app.core.errors import ValidationFailed
from app.models.admin import PushSubscription, ReminderDelivery
from app.services import push
from tests.conftest import API

URL = f"{API}/notifications/push"
NOON = datetime(2026, 12, 2, 7, 45, tzinfo=UTC)  # 13:15 in India


def b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def body(n: int = 1) -> dict:
    key = ec.generate_private_key(ec.SECP256R1()).public_key()
    point = key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return {
        "endpoint": f"https://fcm.googleapis.com/fcm/send/{n}",
        "keys": {"p256dh": b64(point), "auth": b64(os.urandom(16))},
    }


@pytest.fixture
def keys(monkeypatch):
    pub, priv = push.make_keys()
    for name, value in (("public_key", pub), ("private_key", priv), ("subject", "mailto:admin@example.com")):
        monkeypatch.setattr(get_settings(), f"vapid_{name}", value)


@pytest.fixture
def person(client, register, onboard, keys):
    def _person(n=1, **prefs):
        account = register()
        headers = account["headers"]
        onboard(headers)
        client.put(f"{API}/notifications/preferences", headers=headers, json={"meal_reminders": True, **prefs})
        client.put(
            f"{API}/profile/meal-schedule",
            headers=headers,
            json=[{"meal_period": "lunch", "start_time": "12:00", "end_time": "15:00", "enabled": True}],
        )
        assert client.post(URL, headers=headers, json=body(n)).status_code == 204
        return headers

    return _person


class Recorder:
    def __init__(self, status=201):
        self.status, self.sent = status, []

    def __call__(self, sub, payload):
        self.sent.append((sub.endpoint, payload))
        return self.status


def test_off_without_keys(client, auth_headers, db) -> None:
    assert client.get(URL).status_code == 401
    assert client.get(URL, headers=auth_headers).json() == {"available": False, "public_key": None}
    assert client.post(URL, headers=auth_headers, json=body()).status_code == 503
    assert push.send_due(db, NOON, Recorder()) == 0


@pytest.mark.parametrize(
    "url",
    [
        "http://fcm.googleapis.com/x",
        "https://127.0.0.1/x",
        "https://fcm.googleapis.com.evil.com/x",
        "https://evilnotify.windows.com/x",
        "https://fcm.googleapis.com:8080/x",
        "https://u:p@fcm.googleapis.com/x",
        "https://fcm.googleapis.com:bad/x",
    ],
)
def test_only_known_push_services(url) -> None:
    with pytest.raises(ValidationFailed):
        push.check_endpoint(url)


def test_public_key_only_is_shown(client, auth_headers, keys) -> None:
    out = client.get(URL, headers=auth_headers).json()
    assert out == {"available": True, "public_key": get_settings().vapid_public_key}
    assert len(base64.urlsafe_b64decode(out["public_key"] + "=")) == 65


def test_sends_once_and_respects_the_daily_limit(person, db) -> None:
    person()
    rec = Recorder()
    assert push.send_due(db, NOON, rec) == 1
    assert push.send_due(db, NOON + timedelta(minutes=5), rec) == 0
    assert rec.sent[0][1]["link"] == "/app/recommendations"


@pytest.mark.parametrize("prefs", [{"meal_reminders": False}, {"max_per_day": 0}, {"quiet_start": "13:00", "quiet_end": "14:00"}])
def test_nothing_when_not_wanted(person, db, prefs) -> None:
    person(**prefs)
    assert push.send_due(db, NOON, Recorder()) == 0


def test_dead_address_is_removed_and_one_failure_does_not_stop_others(person, db) -> None:
    person(1)
    person(2)

    def sender(sub, payload):
        if sub.endpoint.endswith("/1"):
            return 410
        return 201

    assert push.send_due(db, NOON, sender) == 1
    assert [s.endpoint[-1] for s in db.query(PushSubscription)] == ["2"]


def test_one_browser_belongs_to_the_last_person_and_owner_can_remove_it(person, client, db) -> None:
    first, second = person(1), person(1)
    assert db.query(PushSubscription).count() == 1
    endpoint = body(1)["endpoint"]
    client.request("DELETE", URL, headers=first, json={"endpoint": endpoint})
    assert db.query(PushSubscription).count() == 1
    client.request("DELETE", URL, headers=second, json={"endpoint": endpoint})
    assert db.query(PushSubscription).count() == 0


def test_keeps_five_devices_and_hides_addresses_from_export(person, client, db) -> None:
    headers = person(0)
    for n in range(1, 8):
        client.post(URL, headers=headers, json=body(n))
    assert db.query(PushSubscription).count() == push.MAX_PER_USER
    assert "fcm.googleapis.com" not in client.get(f"{API}/privacy/export", headers=headers).text


def test_deleting_the_account_stops_push(person, client, db) -> None:
    headers = person()
    client.request("DELETE", f"{API}/privacy/account", headers=headers, json={"confirm": "DELETE"})
    assert db.query(PushSubscription).count() == 0


def test_real_sender_encrypts_and_signs(person, db, monkeypatch) -> None:
    person()
    import requests

    seen = {}

    def fake_post(self, url, **kw):
        seen.update(url=url, **kw)
        resp = requests.Response()
        resp.status_code = 201
        return resp

    monkeypatch.setattr(requests.Session, "post", fake_post)
    assert push.send_due(db, NOON) == 1
    assert b"lunch" not in seen["data"]
    assert "vapid" in str(seen["headers"]).lower()


def test_worker_runs_on_time_and_survives_failures(session_factory, monkeypatch) -> None:
    def boom(_db):
        raise RuntimeError

    calls = []
    monkeypatch.setattr(worker, "JOBS", [("bad", 60, boom), ("good", 300, calls.append)])
    last: dict[str, float] = {}
    assert worker.run_pending(last, 0, session_factory) == ["good"]
    assert worker.run_pending(last, 100, session_factory) == []
    assert worker.run_pending(last, 300, session_factory) == ["good"]


def test_old_delivery_records_are_removed(person, db) -> None:
    person()
    push.send_due(db, NOON, Recorder())
    push.forget_old_deliveries(db, NOON + timedelta(days=3))
    assert db.query(ReminderDelivery).count() == 1
    push.forget_old_deliveries(db, NOON + timedelta(days=9))
    assert db.query(ReminderDelivery).count() == 0

from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.profile import Consent, HealthProfile
from tests.conftest import API


def test_sensitive_fields_require_consent(client: TestClient, auth_headers) -> None:
    for payload in (
        {"medications": "metformin"},
        {"conditions": "type 2 diabetes", "consent": False},
        {"is_pregnant": True},
        {"eating_disorder_history": True},
    ):
        resp = client.put(f"{API}/profile/health", headers=auth_headers, json=payload)
        assert resp.status_code == 403, payload
        assert resp.json()["error"]["code"] == "CONSENT_REQUIRED"


def test_health_profile_encrypted_at_rest(client: TestClient, register, db: Session) -> None:
    user = register()
    resp = client.put(
        f"{API}/profile/health",
        headers=user["headers"],
        json={"consent": True, "medications": "levothyroxine 50mcg", "conditions": "hypothyroidism"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["consent_given"] is True
    assert body["medications"] == "levothyroxine 50mcg"
    assert body["requires_supervision"] is True  # declared condition

    row = db.scalar(select(HealthProfile))
    assert row is not None
    assert row.medications_enc and "levothyroxine" not in row.medications_enc
    assert row.conditions_enc and "hypothyroidism" not in row.conditions_enc
    assert row.requires_supervision is True

    consents = db.scalars(select(Consent)).all()
    assert len(consents) == 1 and consents[0].consent_type == "health_data" and consents[0].revoked_at is None

    again = client.get(f"{API}/profile/health", headers=user["headers"]).json()
    assert again["conditions"] == "hypothyroidism"


def test_repeated_consent_does_not_duplicate_consent_rows(client: TestClient, auth_headers, db: Session) -> None:
    for _ in range(2):
        assert (
            client.put(f"{API}/profile/health", headers=auth_headers, json={"consent": True, "is_pregnant": True}).status_code
            == 200
        )
    assert len(db.scalars(select(Consent)).all()) == 1


def test_delete_health_profile_wipes_and_revokes(client: TestClient, auth_headers, db: Session) -> None:
    client.put(f"{API}/profile/health", headers=auth_headers, json={"consent": True, "medications": "x"})
    resp = client.delete(f"{API}/profile/health", headers=auth_headers)
    assert resp.status_code == 204
    body = client.get(f"{API}/profile/health", headers=auth_headers).json()
    assert body["consent_given"] is False
    assert body["medications"] is None
    row = db.scalar(select(HealthProfile))
    assert row is not None and row.medications_enc is None
    assert all(c.revoked_at is not None for c in db.scalars(select(Consent)))


def test_minor_requires_supervision_without_health_data(client: TestClient, auth_headers) -> None:
    today = date.today()
    client.patch(f"{API}/profile", headers=auth_headers, json={"birth_date": f"{today.year - 15}-01-01"})
    body = client.get(f"{API}/profile/health", headers=auth_headers).json()
    assert body["requires_supervision"] is True
    assert body["consent_given"] is False


def test_health_changes_are_audited_without_phi(client: TestClient, auth_headers, db: Session) -> None:
    from app.models.admin import AuditLog

    client.put(f"{API}/profile/health", headers=auth_headers, json={"consent": True, "medications": "warfarin"})
    entries = [a for a in db.scalars(select(AuditLog)) if a.action.startswith("health_profile")]
    assert entries
    assert all("warfarin" not in str(e.meta) for e in entries)

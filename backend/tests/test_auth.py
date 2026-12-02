from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.admin import AuditLog
from app.models.user import RefreshToken
from app.services.email import OutboxEmailSender, get_email_sender
from tests.conftest import API


def test_health(client: TestClient) -> None:
    resp = client.get(f"{API}/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "version": "0.1.0"}


def test_register_returns_token_pair_and_user(client: TestClient) -> None:
    resp = client.post(
        f"{API}/auth/register",
        json={"email": "Asha@Example.com", "password": "long-enough-pw", "full_name": "Asha"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 1800
    assert body["access_token"] and body["refresh_token"]
    user = body["user"]
    assert user["email"] == "asha@example.com"
    assert user["role"] == "user"
    assert user["onboarding_completed"] is False
    assert set(user) == {"id", "email", "full_name", "role", "onboarding_completed", "created_at"}


def test_register_duplicate_email_conflict(client: TestClient, register) -> None:
    register(email="dup@example.com")
    resp = client.post(
        f"{API}/auth/register",
        json={"email": "DUP@example.com", "password": "long-enough-pw", "full_name": "Dup"},
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "CONFLICT"


def test_register_short_password_is_validation_error(client: TestClient) -> None:
    resp = client.post(f"{API}/auth/register", json={"email": "a@example.com", "password": "zq9x", "full_name": "A"})
    assert resp.status_code == 422
    err = resp.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert "zq9x" not in resp.text  # submitted values are never echoed


def test_login_and_me(client: TestClient, register) -> None:
    reg = register(email="me@example.com")
    resp = client.post(f"{API}/auth/login", json={"email": "me@example.com", "password": reg["password"]})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    me = client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "me@example.com"


def test_login_wrong_password_and_unknown_user_same_error(client: TestClient, register) -> None:
    register(email="known@example.com")
    wrong = client.post(f"{API}/auth/login", json={"email": "known@example.com", "password": "nope-nope-nope"})
    unknown = client.post(f"{API}/auth/login", json={"email": "ghost@example.com", "password": "nope-nope-nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_me_requires_valid_token(client: TestClient) -> None:
    assert client.get(f"{API}/auth/me").status_code == 401
    bad = client.get(f"{API}/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "UNAUTHORIZED"


def test_refresh_rotates_and_detects_reuse(client: TestClient, register) -> None:
    reg = register()
    first = reg["refresh_token"]
    resp = client.post(f"{API}/auth/refresh", json={"refresh_token": first})
    assert resp.status_code == 200
    second = resp.json()["refresh_token"]
    assert second != first

    # Re-using the rotated token fails and revokes the whole family.
    reuse = client.post(f"{API}/auth/refresh", json={"refresh_token": first})
    assert reuse.status_code == 401
    after = client.post(f"{API}/auth/refresh", json={"refresh_token": second})
    assert after.status_code == 401


def test_refresh_expired_token_rejected(client: TestClient, register, db: Session) -> None:
    reg = register()
    for token in db.scalars(select(RefreshToken)):
        token.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db.commit()
    resp = client.post(f"{API}/auth/refresh", json={"refresh_token": reg["refresh_token"]})
    assert resp.status_code == 401


def test_logout_revokes_refresh_token(client: TestClient, register) -> None:
    reg = register()
    assert client.post(f"{API}/auth/logout", json={"refresh_token": reg["refresh_token"]}).status_code == 204
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": reg["refresh_token"]}).status_code == 401


def test_refresh_tokens_stored_hashed(client: TestClient, register, db: Session) -> None:
    reg = register()
    hashes = db.scalars(select(RefreshToken.token_hash)).all()
    assert reg["refresh_token"] not in hashes
    assert all(len(h) == 64 for h in hashes)


def test_password_reset_flow_single_use(client: TestClient, register) -> None:
    sender = get_email_sender()
    assert isinstance(sender, OutboxEmailSender)
    sender.outbox.clear()
    reg = register(email="reset@example.com")

    # Unknown email: same response, nothing sent (no enumeration).
    unknown = client.post(f"{API}/auth/password-reset/request", json={"email": "nobody@example.com"})
    assert unknown.status_code == 202
    assert sender.outbox == []

    resp = client.post(f"{API}/auth/password-reset/request", json={"email": "reset@example.com"})
    assert resp.status_code == 202
    assert len(sender.outbox) == 1
    token = sender.outbox[0].meta["token"]

    ok = client.post(f"{API}/auth/password-reset/confirm", json={"token": token, "new_password": "brand-new-password"})
    assert ok.status_code == 204
    # Old refresh tokens are revoked, old password fails, new one works.
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": reg["refresh_token"]}).status_code == 401
    assert (
        client.post(f"{API}/auth/login", json={"email": "reset@example.com", "password": reg["password"]}).status_code
        == 401
    )
    assert (
        client.post(
            f"{API}/auth/login", json={"email": "reset@example.com", "password": "brand-new-password"}
        ).status_code
        == 200
    )
    # Token cannot be reused.
    again = client.post(f"{API}/auth/password-reset/confirm", json={"token": token, "new_password": "another-password1"})
    assert again.status_code == 422


def test_access_token_cannot_be_used_as_reset_token(client: TestClient, register) -> None:
    reg = register()
    resp = client.post(
        f"{API}/auth/password-reset/confirm",
        json={"token": reg["access_token"], "new_password": "brand-new-password"},
    )
    assert resp.status_code == 422


def test_auth_events_are_audited_without_secrets(client: TestClient, register, db: Session) -> None:
    reg = register()
    client.post(f"{API}/auth/logout", json={"refresh_token": reg["refresh_token"]})
    actions = {a.action for a in db.scalars(select(AuditLog))}
    assert {"auth.register", "auth.logout"} <= actions
    for entry in db.scalars(select(AuditLog)):
        assert reg["refresh_token"] not in str(entry.meta)


def test_auth_rate_limited(client: TestClient, monkeypatch) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "rate_limit_auth_per_minute", 3)
    codes = [
        client.post(f"{API}/auth/login", json={"email": "x@example.com", "password": "whatever-123"}).status_code
        for _ in range(5)
    ]
    assert codes[:3] == [401, 401, 401]
    assert codes[3] == 429
    last = client.post(f"{API}/auth/login", json={"email": "x@example.com", "password": "whatever-123"})
    assert last.json()["error"]["code"] == "RATE_LIMITED"
    assert int(last.headers["Retry-After"]) >= 1

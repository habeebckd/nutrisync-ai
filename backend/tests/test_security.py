from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from app.core.logging import REDACTED, RedactionFilter, redact_text
from app.core.security import (
    FieldEncryptionError,
    decrypt_field,
    encrypt_field,
    hash_password,
    verify_password,
)
from tests.conftest import API


def test_encryption_round_trip() -> None:
    secret = "Atorvastatin 10 mg — नाइट"
    token = encrypt_field(secret)
    assert token is not None and secret not in token
    assert decrypt_field(token) == secret
    assert encrypt_field(None) is None and encrypt_field("") is None
    assert decrypt_field(None) is None
    # Fernet tokens are non-deterministic.
    assert encrypt_field(secret) != token


def test_decrypting_tampered_value_fails() -> None:
    token = encrypt_field("x")
    assert token is not None
    with pytest.raises(FieldEncryptionError):
        decrypt_field(token[:-4] + "AAAA")


def test_password_hashing_handles_long_passwords() -> None:
    long_pw = "p" * 100
    hashed = hash_password(long_pw)
    assert verify_password(long_pw, hashed)
    assert not verify_password("p" * 72, hashed)  # no silent truncation at 72 bytes
    assert not verify_password("anything", "not-a-hash")


def test_redact_text_patterns() -> None:
    text = 'medications="metformin 500" password=hunter2 Authorization: Bearer abc.def.ghi token: xyz'
    out = redact_text(text)
    for leaked in ("metformin", "hunter2", "abc.def.ghi", "xyz"):
        assert leaked not in out
    assert REDACTED in out


def test_redaction_filter_scrubs_args_and_dicts(caplog: pytest.LogCaptureFixture) -> None:
    log = logging.getLogger("nutrisync.test.redaction")
    log.addFilter(RedactionFilter())
    with caplog.at_level(logging.INFO, logger="nutrisync.test.redaction"):
        log.info("payload %s", {"medications": "warfarin", "conditions": ["asthma"], "kcal": 500})
        log.info("conditions=%s", "diabetes")
    joined = " ".join(r.getMessage() for r in caplog.records)
    assert "warfarin" not in joined and "asthma" not in joined and "diabetes" not in joined
    assert "500" in joined


def test_security_headers_and_request_id(client: TestClient) -> None:
    resp = client.get(f"{API}/health", headers={"X-Request-ID": "abc-123"})
    assert resp.headers["X-Request-ID"] == "abc-123"
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert resp.headers["Content-Security-Policy"].startswith("default-src 'none'")
    assert resp.headers["Cache-Control"] == "no-store"
    # Unsafe request ids are replaced.
    resp = client.get(f"{API}/health", headers={"X-Request-ID": "bad id\nwith newline"})
    assert resp.headers["X-Request-ID"] != "bad id\nwith newline"


def test_error_envelope_for_unknown_route(client: TestClient) -> None:
    resp = client.get(f"{API}/does-not-exist")
    assert resp.status_code == 404
    assert resp.json() == {"error": {"code": "NOT_FOUND", "message": "Not Found", "details": None}}


def test_openapi_served(client: TestClient) -> None:
    assert client.get("/api/openapi.json").status_code == 200


def test_production_requires_secrets() -> None:
    from pydantic import ValidationError

    from app.core.config import Settings

    with pytest.raises(ValidationError):
        Settings(app_env="production", jwt_secret="change-me", field_encryption_key=None)

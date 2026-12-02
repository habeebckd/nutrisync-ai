"""Password hashing, JWT access tokens, opaque refresh tokens and field encryption."""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# bcrypt only uses the first 72 bytes; pre-hash longer inputs so long passwords
# are not silently truncated.
_BCRYPT_MAX = 72


def _password_bytes(password: str) -> bytes:
    raw = password.encode("utf-8")
    if len(raw) > _BCRYPT_MAX:
        raw = hashlib.sha256(raw).hexdigest().encode("ascii")
    return raw


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_password_bytes(password), bcrypt.gensalt(rounds=get_settings().bcrypt_rounds)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_password_bytes(password), password_hash.encode("ascii"))
    except ValueError:
        return False


# A fixed hash used to equalise timing when the user does not exist.
@lru_cache
def _dummy_hash() -> str:
    return hash_password("nutrisync-timing-equaliser")


def dummy_verify() -> None:
    verify_password("not-the-password", _dummy_hash())


# ---------------------------------------------------------------- JWT


def create_access_token(user_id: uuid.UUID, role: str) -> tuple[str, int]:
    settings = get_settings()
    now = datetime.now(UTC)
    ttl = timedelta(minutes=settings.jwt_access_ttl_minutes)
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + ttl).timestamp()),
        "jti": secrets.token_hex(8),
    }
    token = jwt.encode(payload, settings.resolved_jwt_secret(), algorithm=settings.jwt_algorithm)
    return token, int(ttl.total_seconds())


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    """Decode and validate a JWT; raises jwt.InvalidTokenError on any problem."""
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.resolved_jwt_secret(),
        algorithms=[settings.jwt_algorithm],
        options={"require": ["exp", "sub", "type"]},
    )
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("wrong token type")
    return payload


def create_password_reset_token(user_id: uuid.UUID, password_hash: str) -> str:
    """Stateless single-use reset token: bound to a fingerprint of the current
    password hash, so it stops working as soon as the password changes."""
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "type": "password_reset",
        "pwf": password_fingerprint(password_hash),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.password_reset_ttl_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.resolved_jwt_secret(), algorithm=settings.jwt_algorithm)


def password_fingerprint(password_hash: str) -> str:
    return hashlib.sha256(password_hash.encode("ascii")).hexdigest()[:16]


# ---------------------------------------------------------------- refresh tokens


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


# ---------------------------------------------------------------- field encryption


class FieldEncryptionError(RuntimeError):
    pass


@lru_cache
def _fernet() -> Fernet:
    settings = get_settings()
    key = settings.field_encryption_key
    if not key:
        if settings.is_production:  # pragma: no cover - settings validation prevents this
            raise FieldEncryptionError("FIELD_ENCRYPTION_KEY is not configured")
        key = Fernet.generate_key().decode()
        object.__setattr__(settings, "field_encryption_key", key)
        logger.warning("FIELD_ENCRYPTION_KEY not set; using an ephemeral development key")
    return Fernet(key.encode())


def reset_crypto_cache() -> None:
    _fernet.cache_clear()


def encrypt_field(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_field(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise FieldEncryptionError("could not decrypt field") from exc


def hash_identifier(value: str) -> str:
    """Keyed hash for identifiers stored at rest (IP addresses, external IDs)."""
    secret = get_settings().resolved_jwt_secret().encode()
    return hmac.new(secret, value.encode("utf-8"), hashlib.sha256).hexdigest()[:32]

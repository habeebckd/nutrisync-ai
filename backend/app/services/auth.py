"""Local authentication: registration, login, refresh rotation, password reset."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import Conflict, Unauthorized, ValidationFailed
from app.core.security import (
    constant_time_equals,
    create_access_token,
    create_password_reset_token,
    decode_token,
    dummy_verify,
    hash_password,
    hash_token,
    new_refresh_token,
    password_fingerprint,
    verify_password,
)
from app.models.user import RefreshToken, User
from app.schemas.auth import AuthResponse, TokenPair, UserOut
from app.services.audit import record_audit
from app.services.email import EmailMessage
from app.services.profile import ensure_profile


def normalise_email(email: str) -> str:
    return email.strip().lower()


def user_out(user: User) -> UserOut:
    completed = bool(user.profile and user.profile.onboarding_completed_at)
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        onboarding_completed=completed,
        created_at=user.created_at,
    )


def _issue_tokens(db: Session, user: User) -> TokenPair:
    access, expires_in = create_access_token(user.id, user.role)
    refresh = new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(refresh),
            expires_at=datetime.now(UTC) + timedelta(days=get_settings().jwt_refresh_ttl_days),
        )
    )
    return TokenPair(access_token=access, refresh_token=refresh, expires_in=expires_in)


def register(db: Session, *, email: str, password: str, full_name: str, ip: str | None) -> AuthResponse:
    email = normalise_email(email)
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise Conflict("An account with this email already exists")
    user = User(email=email, password_hash=hash_password(password), full_name=full_name, role="user")
    db.add(user)
    db.flush()
    ensure_profile(db, user)
    tokens = _issue_tokens(db, user)
    record_audit(db, "auth.register", actor_user_id=user.id, entity="user", entity_id=user.id, ip=ip)
    db.commit()
    db.refresh(user)
    return AuthResponse(**tokens.model_dump(), user=user_out(user))


def login(db: Session, *, email: str, password: str, ip: str | None) -> AuthResponse:
    user = db.scalar(select(User).where(User.email == normalise_email(email)))
    if user is None:
        dummy_verify()
        raise Unauthorized("Invalid email or password")
    if not verify_password(password, user.password_hash) or not user.is_active or user.deleted_at:
        record_audit(db, "auth.login_failed", actor_user_id=user.id, entity="user", entity_id=user.id, ip=ip)
        db.commit()
        raise Unauthorized("Invalid email or password")
    tokens = _issue_tokens(db, user)
    record_audit(db, "auth.login", actor_user_id=user.id, entity="user", entity_id=user.id, ip=ip)
    db.commit()
    return AuthResponse(**tokens.model_dump(), user=user_out(user))


def _revoke_all(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


def refresh(db: Session, *, refresh_token: str, ip: str | None) -> TokenPair:
    record = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh_token)))
    if record is None:
        raise Unauthorized("Invalid refresh token")
    now = datetime.now(UTC)
    if record.revoked_at is not None:
        # Reuse of a rotated token: assume theft and revoke the whole family.
        _revoke_all(db, record.user_id)
        record_audit(db, "auth.refresh_reuse_detected", actor_user_id=record.user_id, ip=ip)
        db.commit()
        raise Unauthorized("Invalid refresh token")
    if record.expires_at <= now:
        raise Unauthorized("Refresh token expired")
    user = db.get(User, record.user_id)
    if user is None or not user.is_active or user.deleted_at is not None:
        raise Unauthorized("Invalid refresh token")
    record.revoked_at = now
    tokens = _issue_tokens(db, user)
    db.commit()
    return tokens


def logout(db: Session, *, refresh_token: str, ip: str | None) -> None:
    record = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh_token)))
    if record is not None and record.revoked_at is None:
        record.revoked_at = datetime.now(UTC)
        record_audit(db, "auth.logout", actor_user_id=record.user_id, ip=ip)
        db.commit()


def request_password_reset(db: Session, *, email: str, ip: str | None) -> EmailMessage | None:
    """Return the reset email to deliver, or None when there is no active account."""
    user = db.scalar(select(User).where(User.email == normalise_email(email)))
    if user is None or not user.is_active or user.deleted_at is not None:
        return None
    token = create_password_reset_token(user.id, user.password_hash)
    settings = get_settings()
    link = f"{settings.public_web_url.rstrip('/')}/reset-password?token={token}"
    message = EmailMessage(
        to=user.email,
        subject=f"Reset your {settings.app_name} password",
        body=(
            f"Open this link to choose a new password:\n\n{link}\n\n"
            f"It works once and expires in {settings.password_reset_ttl_minutes} minutes. "
            "If you did not ask for this, ignore this email; your password stays the same.\n"
        ),
        meta={"purpose": "password_reset", "token": token},
    )
    record_audit(db, "auth.password_reset_requested", actor_user_id=user.id, ip=ip)
    db.commit()
    return message


def confirm_password_reset(db: Session, *, token: str, new_password: str, ip: str | None) -> None:
    invalid = ValidationFailed("Invalid or expired reset token")
    try:
        payload = decode_token(token, "password_reset")
        user_id = uuid.UUID(payload["sub"])
    except (jwt.InvalidTokenError, ValueError, KeyError):
        raise invalid from None
    user = db.get(User, user_id)
    if user is None or not user.is_active or user.deleted_at is not None:
        raise invalid
    if not constant_time_equals(str(payload.get("pwf", "")), password_fingerprint(user.password_hash)):
        raise invalid  # already used (password changed since the token was issued)
    user.password_hash = hash_password(new_password)
    _revoke_all(db, user.id)
    record_audit(db, "auth.password_reset", actor_user_id=user.id, ip=ip)
    db.commit()

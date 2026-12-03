"""Application settings loaded from environment variables (pydantic-settings)."""

from __future__ import annotations

import logging
import secrets
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

logger = logging.getLogger(__name__)

DEFAULT_RECO_WEIGHTS: dict[str, float] = {
    "nutrition_fit": 0.40,
    "preference": 0.20,
    "budget": 0.15,
    "time_fit": 0.10,
    "variety": 0.10,
    "confidence": 0.05,
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    app_name: str = "NutriSync AI"
    api_prefix: str = "/api/v1"

    database_url: str = "sqlite:///./nutrisync.db"
    redis_url: str | None = None

    jwt_secret: str | None = None
    jwt_algorithm: str = "HS256"
    jwt_access_ttl_minutes: int = 30
    jwt_refresh_ttl_days: int = 14
    password_reset_ttl_minutes: int = 30
    public_web_url: str = "http://localhost:5173"
    bcrypt_rounds: int = Field(default=12, ge=4, le=16)

    field_encryption_key: str | None = None

    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=lambda: ["http://localhost:5173"])
    default_timezone: str = "Asia/Kolkata"
    default_currency: str = "INR"

    # Only local JWT auth is implemented; Supabase validation is an open item (ISSUES_AND_FIXES).
    auth_provider: Literal["local"] = "local"

    # Outbound email. Without smtp_host, messages stay in a small in-memory outbox.
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_security: Literal["starttls", "ssl"] = "starttls"
    smtp_username: str | None = None
    smtp_password: str | None = Field(default=None, repr=False)
    smtp_from: str | None = None

    # Push reminders while the app is closed. All three are needed (see app.services.push).
    vapid_public_key: str | None = None
    vapid_private_key: str | None = Field(default=None, repr=False)
    vapid_subject: str | None = None  # "mailto:you@example.com"

    rate_limit_enabled: bool = True
    rate_limit_auth_per_minute: int = 20
    rate_limit_assistant_per_minute: int = 30

    llm_provider: Literal["mock", "anthropic"] = "mock"
    llm_model: str = "claude-sonnet-5-5"
    llm_max_tokens: int = 16000
    llm_effort: Literal["low", "medium", "high", "xhigh", "max"] = "low"
    llm_server_fallback: bool = True  # server-side refusal fallback (beta) for claude-* models
    llm_max_tool_rounds: int = 4
    anthropic_api_key: str | None = None

    reco_weights: dict[str, float] = Field(default_factory=lambda: dict(DEFAULT_RECO_WEIGHTS))

    swiggy_enabled: bool = False
    open_food_facts_enabled: bool = True
    food_images_enabled: bool = True
    account_purge_days: int = 30
    consent_version: str = "2026-12-01"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("reco_weights")
    @classmethod
    def _validate_weights(cls, value: dict[str, float]) -> dict[str, float]:
        unknown = set(value) - set(DEFAULT_RECO_WEIGHTS)
        if unknown:
            raise ValueError(f"unknown recommendation weight keys: {sorted(unknown)}")
        merged = {**DEFAULT_RECO_WEIGHTS, **value}
        if any(w < 0 for w in merged.values()) or sum(merged.values()) <= 0:
            raise ValueError("recommendation weights must be non-negative and not all zero")
        return merged

    @model_validator(mode="after")
    def _require_secrets_in_production(self) -> Settings:
        if self.app_env == "production":
            if not self.jwt_secret or self.jwt_secret == "change-me" or len(self.jwt_secret) < 32:
                raise ValueError("JWT_SECRET must be set to a strong value in production")
            if not self.field_encryption_key:
                raise ValueError("FIELD_ENCRYPTION_KEY must be set in production")
        if self.smtp_host and not self.smtp_from:
            raise ValueError("SMTP_FROM must be set when SMTP_HOST is set")
        return self

    def resolved_jwt_secret(self) -> str:
        if not self.jwt_secret or self.jwt_secret == "change-me":
            # Development only: an ephemeral secret means tokens die on restart.
            object.__setattr__(self, "jwt_secret", secrets.token_urlsafe(48))
            logger.warning("JWT_SECRET not set; using an ephemeral development secret")
        assert self.jwt_secret is not None
        return self.jwt_secret

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()

"""Test configuration: in-memory SQLite, runtime-generated secrets."""

from __future__ import annotations

import os
import secrets

from cryptography.fernet import Fernet

# Must run before any app import reads settings.
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET"] = secrets.token_urlsafe(48)
os.environ["FIELD_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
os.environ["RATE_LIMIT_AUTH_PER_MINUTE"] = "10000"
os.environ["RATE_LIMIT_ASSISTANT_PER_MINUTE"] = "10000"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ.pop("ANTHROPIC_API_KEY", None)

from collections.abc import Callable, Iterator  # noqa: E402
from typing import Any  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.models  # noqa: E402,F401
from app.core.rate_limit import limiter  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import build_engine, get_db  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture
def engine() -> Iterator[Engine]:
    eng = build_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture
def db(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    session = session_factory()
    yield session
    session.close()


@pytest.fixture
def client(session_factory: sessionmaker[Session]) -> Iterator[TestClient]:
    limiter.reset()
    application = create_app()

    def _get_db() -> Iterator[Session]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    application.dependency_overrides[get_db] = _get_db
    with TestClient(application) as test_client:
        yield test_client


API = "/api/v1"


@pytest.fixture
def register(client: TestClient) -> Callable[..., dict[str, Any]]:
    counter = {"n": 0}

    def _register(email: str | None = None, password: str = "correct-horse-battery", **extra: Any) -> dict[str, Any]:
        counter["n"] += 1
        email = email or f"user{counter['n']}_{secrets.token_hex(3)}@example.com"
        resp = client.post(
            f"{API}/auth/register",
            json={"email": email, "password": password, "full_name": extra.get("full_name", "Test User")},
        )
        assert resp.status_code == 201, resp.text
        body = resp.json()
        body["headers"] = {"Authorization": f"Bearer {body['access_token']}"}
        body["password"] = password
        return body

    return _register


@pytest.fixture
def auth_headers(register: Callable[..., dict[str, Any]]) -> dict[str, str]:
    return register()["headers"]

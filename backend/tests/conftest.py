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
os.environ["FOOD_IMAGES_ENABLED"] = "false"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ.pop("ANTHROPIC_API_KEY", None)

from collections.abc import Callable, Iterator  # noqa: E402
from typing import Any  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import NullPool, StaticPool  # noqa: E402

import app.models  # noqa: E402,F401
from app.core.rate_limit import limiter  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import build_engine, get_db  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture
def engine() -> Iterator[Engine]:
    url = os.environ.get("TEST_DATABASE_URL", "sqlite://")
    eng = build_engine(url, poolclass=StaticPool if url == "sqlite://" else NullPool)
    if url != "sqlite://":  # the test database is wiped: never point this at real data
        assert eng.url.database == "nutrisync_test"
        Base.metadata.drop_all(eng)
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


@pytest.fixture
def seeded(session_factory: sessionmaker[Session]) -> None:
    from app.seed.loader import seed_all

    with session_factory() as session:
        seed_all(session)


ONBOARDING_PROFILE = {
    "birth_date": "1994-05-10",
    "sex_for_calculation": "female",
    "height_cm": 160,
    "weight_kg": 60,
    "activity_level": "light",
    "goal": "maintain",
    "diet_type": "veg",
    "timezone": "Asia/Kolkata",
}


@pytest.fixture
def onboard(client: TestClient) -> Callable[..., dict[str, Any]]:
    def _onboard(headers: dict[str, str], **overrides: Any) -> dict[str, Any]:
        resp = client.patch(f"{API}/profile", headers=headers, json={**ONBOARDING_PROFILE, **overrides})
        assert resp.status_code == 200, resp.text
        done = client.post(f"{API}/profile/complete-onboarding", headers=headers)
        assert done.status_code == 200, done.text
        return done.json()

    return _onboard


def food_id(client: TestClient, headers: dict[str, str], name: str) -> str:
    resp = client.get(f"{API}/foods", headers=headers, params={"q": name, "page_size": 5})
    assert resp.status_code == 200, resp.text
    items = resp.json()["items"]
    assert items, f"no food found for {name!r}"
    return items[0]["id"]

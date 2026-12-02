"""The Alembic migration chain builds the same schema as the ORM metadata."""

from __future__ import annotations

import warnings
from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect

import app.models  # noqa: F401
from app.db.base import Base

BACKEND = Path(__file__).resolve().parents[1]


def _config(url: str) -> Config:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    cfg.attributes["configure_logger"] = False
    return cfg


def test_upgrade_matches_models_and_downgrades(tmp_path: Path) -> None:
    url = f"sqlite:///{(tmp_path / 'migrate.db').as_posix()}"
    cfg = _config(url)
    command.upgrade(cfg, "head")

    engine = create_engine(url)
    with engine.connect() as conn:
        tables = set(inspect(conn).get_table_names())
        assert set(Base.metadata.tables) <= tables
        index_sql = conn.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE type='index' AND name='ix_food_aliases_alias_lower'"
        ).scalar()
        assert index_sql is not None and "lower(alias)" in index_sql
        with warnings.catch_warnings():
            # Expression-based indexes cannot be reflected for comparison.
            warnings.simplefilter("ignore")
            diff = compare_metadata(MigrationContext.configure(conn, opts={"compare_type": True}), Base.metadata)
    diff = [d for d in diff if not (d[0] in {"add_index", "remove_index"} and "alias_lower" in str(d[1].name))]
    assert diff == []

    command.downgrade(cfg, "base")
    with engine.connect() as conn:
        assert set(inspect(conn).get_table_names()) <= {"alembic_version"}
    engine.dispose()


def test_offline_postgres_sql_renders() -> None:
    import io

    buffer = io.StringIO()
    cfg = _config("postgresql+psycopg://user:pass@localhost/db")
    cfg.output_buffer = buffer
    command.upgrade(cfg, "head", sql=True)
    sql = buffer.getvalue()
    assert "CREATE TABLE users" in sql
    assert "JSONB" in sql
    assert "lower(alias)" in sql
    assert "TIMESTAMP WITH TIME ZONE" in sql

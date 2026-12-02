"""Seed the catalogue: `python -m app.seed.run [--create-all]`.

Expects migrations to be applied (`alembic upgrade head`). `--create-all`
creates tables directly from metadata (local SQLite convenience only).
"""

from __future__ import annotations

import argparse

import app.models  # noqa: F401
from app.db.base import Base
from app.db.session import get_engine, get_sessionmaker
from app.seed.loader import seed_all


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create-all", action="store_true", help="create tables from metadata first")
    args = parser.parse_args(argv)
    if args.create_all:
        Base.metadata.create_all(get_engine())
    with get_sessionmaker()() as db:
        result = seed_all(db)
    print(", ".join(f"{k}: {v}" for k, v in result.items()))


if __name__ == "__main__":
    main()

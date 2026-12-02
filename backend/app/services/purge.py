"""Purge accounts past retention: run daily with `python -m app.services.purge`."""

from __future__ import annotations

import app.models  # noqa: F401
from app.db.session import get_sessionmaker
from app.services.privacy import purge_deleted_accounts

if __name__ == "__main__":
    with get_sessionmaker()() as session:
        print(f"purged accounts: {purge_deleted_accounts(session)}")

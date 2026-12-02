"""Background jobs: run one copy with `python -m app.worker`.

Sends due push reminders every few minutes and removes expired accounts once a day.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable

from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.core.logging import configure_logging
from app.db.session import get_sessionmaker
from app.services.privacy import purge_deleted_accounts
from app.services.push import forget_old_deliveries, send_due

logger = logging.getLogger(__name__)

TICK_SECONDS = 60
Job = Callable[[Session], object]
JOBS: list[tuple[str, float, Job]] = [
    ("reminders", 300, send_due),
    ("purge", 86400, purge_deleted_accounts),
    ("old-deliveries", 86400, forget_old_deliveries),
]


def run_pending(last: dict[str, float], now: float, open_session: Callable[[], Session]) -> list[str]:
    """Run each job whose time has come. A failing job is logged and tried again next time."""
    ran: list[str] = []
    for name, every, job in JOBS:
        if name in last and now - last[name] < every:
            continue
        last[name] = now
        try:
            with open_session() as db:
                job(db)
            ran.append(name)
        except Exception as exc:
            logger.error("Job %s failed (%s)", name, type(exc).__name__)
    return ran


def main() -> None:
    configure_logging()
    last: dict[str, float] = {}
    while True:
        run_pending(last, time.monotonic(), get_sessionmaker())
        time.sleep(TICK_SECONDS)


if __name__ == "__main__":
    main()

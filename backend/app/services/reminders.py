"""Which reminders are due right now.

Nothing is stored or pushed by the server: the open app asks for due reminders and
shows each id once, up to the user's daily limit.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.admin import NotificationPreference
from app.models.logs import FoodLog, WaterLog
from app.models.user import User
from app.services.ledger.logs import localise, windows_for
from app.services.ledger.meal_periods import Window, in_window
from app.services.nutrition.targets import current_target
from app.services.profile import ensure_profile

WATER_HOURS = (11, 15, 18)
SUMMARY_HOUR = 21


@dataclass(frozen=True)
class Prefs:
    meal_reminders: bool = False
    water_reminders: bool = False
    daily_summary: bool = False
    quiet_start: time | None = None
    quiet_end: time | None = None
    max_per_day: int = 4


@dataclass(frozen=True)
class Reminder:
    id: str
    kind: Literal["meal", "water", "summary"]
    title: str
    body: str
    link: str


def is_quiet(prefs: Prefs, t: time) -> bool:
    if prefs.quiet_start is None or prefs.quiet_end is None or prefs.quiet_start == prefs.quiet_end:
        return False
    return in_window(t, prefs.quiet_start, prefs.quiet_end)


def due_reminders(
    prefs: Prefs,
    windows: Sequence[Window],
    local_now: datetime,
    *,
    logged_periods: Collection[str],
    meals_logged: int,
    water_ml: float,
    water_target_ml: float | None,
) -> list[Reminder]:
    now = local_now.time()
    if prefs.max_per_day == 0 or is_quiet(prefs, now):
        return []
    today = local_now.date()
    due: list[Reminder] = []
    if prefs.meal_reminders:
        for w in windows:
            if not w.enabled or not in_window(now, w.start, w.end) or w.meal_period in logged_periods:
                continue
            # After midnight, an overnight window still belongs to the day it started.
            started = today - timedelta(days=1) if w.start >= w.end and now < w.start else today
            name = w.meal_period.replace("_", " ")
            due.append(
                Reminder(
                    f"meal:{w.meal_period}:{started}", "meal", f"It's {name} time",
                    "Want some ideas, or to log what you had?", "/app/recommendations",
                )
            )
    if (
        prefs.water_reminders
        and local_now.hour in WATER_HOURS
        and (water_target_ml is None or water_ml < water_target_ml)
    ):
        due.append(
            Reminder(
                f"water:{local_now.hour}:{today}", "water", "Time for some water?",
                "A glass now can help if you're thirsty.", "/app/water",
            )
        )
    if prefs.daily_summary and local_now.hour == SUMMARY_HOUR:
        count = "1 item" if meals_logged == 1 else f"{meals_logged} items"
        due.append(
            Reminder(
                f"summary:{today}", "summary", "Your day so far",
                f"You logged {count} today. See your daily report.", "/app/report",
            )
        )
    return due


def load_prefs(db: Session, user: User) -> Prefs:
    row = db.get(NotificationPreference, user.id)
    if row is None:
        return Prefs()
    return Prefs(
        row.meal_reminders, row.water_reminders, row.daily_summary, row.quiet_start, row.quiet_end, row.max_per_day
    )


def reminders_for(db: Session, user: User, now: datetime | None = None) -> tuple[Prefs, list[Reminder]]:
    prefs = load_prefs(db, user)
    today, local_now = localise(ensure_profile(db, user), now or datetime.now(UTC))
    logs = db.execute(
        select(FoodLog.meal_period, FoodLog.local_date).where(
            FoodLog.user_id == user.id,
            FoodLog.status == "confirmed",
            FoodLog.local_date >= today - timedelta(days=1),
            FoodLog.local_date <= today,
        )
    ).all()
    logged = {period for period, day in logs if day == today}
    for w in windows_for(db, user.id):
        # Overnight window after midnight: last night's log counts too.
        if w.start >= w.end and local_now.time() < w.start:
            logged |= {p for p, day in logs if p == w.meal_period and day < today}
    water = db.scalar(
        select(func.coalesce(func.sum(WaterLog.amount_ml), 0)).where(
            WaterLog.user_id == user.id, WaterLog.local_date == today
        )
    )
    target = current_target(db, user.id)
    return prefs, due_reminders(
        prefs,
        windows_for(db, user.id),
        local_now,
        logged_periods=logged,
        meals_logged=sum(1 for _, day in logs if day == today),
        water_ml=float(water or 0),
        water_target_ml=target.water_ml if target else None,
    )

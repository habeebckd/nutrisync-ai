"""Meal-period detection from a user's schedule (windows may cross midnight)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import time

MEAL_ORDER = ("breakfast", "mid_morning", "lunch", "evening_snack", "dinner", "late_night")
# Snacks are optional, so only these are asked about when nothing was logged.
MAIN_MEALS = ("breakfast", "lunch", "dinner")

_FALLBACK_BY_HOUR = (
    (5, "breakfast"),
    (10, "mid_morning"),
    (12, "lunch"),
    (15, "evening_snack"),
    (18, "dinner"),
    (22, "late_night"),
)


@dataclass(frozen=True)
class Window:
    meal_period: str
    start: time
    end: time
    enabled: bool = True


def _m(t: time) -> int:
    return t.hour * 60 + t.minute


def in_window(t: time, start: time, end: time) -> bool:
    s, e, x = _m(start), _m(end), _m(t)
    if s < e:
        return s <= x < e
    return x >= s or x < e  # crosses midnight


def detect_meal_period(local_time: time, windows: Sequence[Window]) -> str:
    enabled = [w for w in windows if w.enabled]
    for w in enabled:
        if in_window(local_time, w.start, w.end):
            return w.meal_period
    if enabled:
        # Between windows: the most recently started window (circular day).
        x = _m(local_time)
        return min(enabled, key=lambda w: (x - _m(w.start)) % 1440).meal_period
    period = "late_night"
    for hour, name in _FALLBACK_BY_HOUR:
        if local_time.hour >= hour:
            period = name
    return period


def window_has_ended(local_time: time, w: Window) -> bool:
    """True if today's occurrence of a same-day window is over. Windows that
    cross midnight continue into the next calendar day and never 'end' today."""
    if _m(w.start) >= _m(w.end):
        return False
    return _m(local_time) >= _m(w.end)

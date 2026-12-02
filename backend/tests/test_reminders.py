from __future__ import annotations

from datetime import UTC, datetime, time

import pytest

from app.models.user import User
from app.services.ledger.meal_periods import Window
from app.services.reminders import Prefs, due_reminders, reminders_for
from tests.conftest import API

ALL_ON = Prefs(meal_reminders=True, water_reminders=True, daily_summary=True)
WINDOWS = [
    Window("lunch", time(12), time(15)),
    Window("dinner", time(19), time(22)),
    Window("late_night", time(22), time(2)),
]


def ids(prefs=ALL_ON, hour=13, minute=0, windows=WINDOWS, **over):
    facts = {"logged_periods": set(), "meals_logged": 0, "water_ml": 0, "water_target_ml": 2000, **over}
    return [r.id for r in due_reminders(prefs, windows, datetime(2026, 12, 2, hour, minute), **facts)]


def test_everything_is_off_by_default() -> None:
    assert all(ids(Prefs(), hour=h) == [] for h in range(24))


def test_meal_reminder_only_in_window_and_only_if_not_logged() -> None:
    assert ids() == ["meal:lunch:2026-12-02"]
    assert ids(hour=16) == []
    assert ids(logged_periods={"lunch"}) == []
    assert ids(windows=[Window("lunch", time(12), time(15), enabled=False)]) == []


def test_overnight_window_keeps_one_id_across_midnight() -> None:
    assert ids(hour=23) == ["meal:late_night:2026-12-02"]
    assert ids(hour=1) == ["meal:late_night:2026-12-01"]


def test_water_stops_at_target() -> None:
    assert "water:15:2026-12-02" in ids(hour=15)
    assert ids(hour=15, water_ml=2000) == []


def test_summary() -> None:
    assert "summary:2026-12-02" in ids(hour=21)


@pytest.mark.parametrize(("hour", "quiet"), [(21, False), (23, True), (3, True), (7, False)])
def test_quiet_hours_cross_midnight(hour, quiet) -> None:
    windows = [Window("dinner", time(0), time(23, 59))]
    prefs = Prefs(meal_reminders=True, quiet_start=time(22), quiet_end=time(7))
    assert (ids(prefs, hour=hour, windows=windows) == []) is quiet


def test_equal_quiet_times_mean_no_quiet_hours_and_zero_means_never() -> None:
    assert ids(Prefs(meal_reminders=True, quiet_start=time(9), quiet_end=time(9)))
    assert ids(Prefs(meal_reminders=True, max_per_day=0)) == []


def test_endpoint_is_opt_in_and_needs_login(client, register) -> None:
    url = f"{API}/notifications/due"
    assert client.get(url).status_code == 401
    headers = register()["headers"]
    prefs = client.get(f"{API}/notifications/preferences", headers=headers).json()
    assert not any(prefs[k] for k in ("meal_reminders", "water_reminders", "daily_summary"))
    assert client.get(url, headers=headers).json() == {"max_per_day": 4, "items": []}


def test_uses_the_users_own_timezone_and_logs(client, register, onboard, db) -> None:
    mine, other = register(), register()
    for account in (mine, other):
        onboard(account["headers"])
        client.put(f"{API}/notifications/preferences", headers=account["headers"], json={"meal_reminders": True})
        client.put(
            f"{API}/profile/meal-schedule",
            headers=account["headers"],
            json=[{"meal_period": "lunch", "start_time": "12:00", "end_time": "15:00", "enabled": True}],
        )
    client.post(
        f"{API}/logs",
        headers=other["headers"],
        json={
            "custom_name": "Rice", "custom_nutrients": {"kcal": 100}, "quantity": 100, "unit": "g",
            "meal_period": "lunch", "consumed_at": "2026-12-02T07:30:00Z",
        },
    )
    now = datetime(2026, 12, 2, 7, 45, tzinfo=UTC)  # 13:15 in India

    def due(account, at):
        user = next(u for u in db.query(User) if u.email == account["user"]["email"])
        return [r.id for r in reminders_for(db, user, at)[1]]

    assert due(mine, now) == ["meal:lunch:2026-12-02"]
    assert due(other, now) == []
    assert due(mine, datetime(2026, 12, 2, 13, 15, tzinfo=UTC)) == []

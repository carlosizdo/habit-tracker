from datetime import UTC, date, datetime, timedelta

import pytest

from app.models import Check, Frequency, Habit
from app.stats import compute_stats, week_start

# Miércoles. La semana va del lunes 23 al domingo 29 de noviembre de 2026.
TODAY = date(2026, 11, 25)
DAILY = Frequency(type="daily")
THREE_A_WEEK = Frequency(type="weekly", times_per_week=3)


def days_ago(n: int) -> date:
    return TODAY - timedelta(days=n)


def make_habit(frequency=DAILY, created: date = date(2026, 1, 1)) -> Habit:
    return Habit(
        id="h1",
        name="Test",
        frequency=frequency,
        created_at=datetime(created.year, created.month, created.day, tzinfo=UTC),
    )


def checks(*dates: date, done: bool = True) -> list[Check]:
    return [Check(habit_id="h1", date=d, done=done) for d in dates]


def stats(dates, frequency=DAILY, created=date(2026, 1, 1), extra=()):
    return compute_stats(make_habit(frequency, created), [*checks(*dates), *extra], TODAY)


def test_week_start_is_monday():
    assert week_start(TODAY) == date(2026, 11, 23)
    assert week_start(date(2026, 11, 23)) == date(2026, 11, 23)
    assert week_start(date(2026, 11, 29)) == date(2026, 11, 23)


# ---------- diarios: rachas ----------


def test_daily_no_checks():
    s = stats([])
    assert (s.current_streak, s.best_streak, s.total_done) == (0, 0, 0)
    assert s.streak_unit == "days"


def test_daily_streak_including_today():
    assert stats([days_ago(0), days_ago(1), days_ago(2)]).current_streak == 3


def test_daily_today_pending_does_not_break_streak():
    assert stats([days_ago(1), days_ago(2)]).current_streak == 2


def test_daily_missed_yesterday_breaks_streak():
    assert stats([days_ago(2), days_ago(3)]).current_streak == 0


def test_daily_unchecked_days_are_ignored():
    s = stats([days_ago(0)], extra=checks(days_ago(1), done=False))
    assert s.current_streak == 1
    assert s.total_done == 1


def test_daily_future_days_are_ignored():
    s = stats([days_ago(0), TODAY + timedelta(days=1)])
    assert s.current_streak == 1
    assert s.total_done == 1


def test_daily_best_streak_is_longest_run():
    dates = [days_ago(n) for n in (0, 1, 5, 6, 7, 8, 20)]
    s = stats(dates)
    assert s.current_streak == 2
    assert s.best_streak == 4


# ---------- semanales: rachas ----------

MON, TUE, WED = date(2026, 11, 23), date(2026, 11, 24), date(2026, 11, 25)


def last_week(*offsets: int) -> list[date]:
    """Días de la semana anterior (0 = lunes 16)."""
    return [date(2026, 11, 16) + timedelta(days=o) for o in offsets]


def two_weeks_ago(*offsets: int) -> list[date]:
    return [date(2026, 11, 9) + timedelta(days=o) for o in offsets]


def test_weekly_current_week_met_counts():
    s = stats([MON, TUE, WED, *last_week(0, 2, 4)], THREE_A_WEEK)
    assert s.streak_unit == "weeks"
    assert s.current_streak == 2


def test_weekly_current_week_in_progress_does_not_break():
    s = stats([MON, *last_week(0, 2, 4), *two_weeks_ago(1, 3, 5)], THREE_A_WEEK)
    assert s.current_streak == 2


def test_weekly_missed_last_week_breaks_streak():
    s = stats([MON, *last_week(0, 1), *two_weeks_ago(1, 3, 5)], THREE_A_WEEK)
    assert s.current_streak == 0
    assert s.best_streak == 1


def test_weekly_best_streak_with_gap():
    older = [date(2026, 10, 5) + timedelta(days=7 * w + d) for w in range(3) for d in (0, 1, 2)]
    s = stats([*older, MON, TUE, WED], THREE_A_WEEK)
    assert s.current_streak == 1
    assert s.best_streak == 3


# ---------- porcentajes ----------


def test_pct_all_done_is_100():
    s = stats([days_ago(n) for n in range(30)])
    assert s.last_7_days_pct == 100.0
    assert s.last_30_days_pct == 100.0


def test_pct_today_pending_is_not_penalised():
    s = stats([days_ago(n) for n in range(1, 7)])
    assert s.last_7_days_pct == 100.0


def test_pct_partial():
    # Hechos hoy y 2 días más de los últimos 7 -> 3/7
    s = stats([days_ago(0), days_ago(2), days_ago(4)])
    assert s.last_7_days_pct == pytest.approx(42.9)


def test_pct_new_habit_only_counts_days_since_creation():
    s = stats([days_ago(0), days_ago(1)], created=days_ago(1))
    assert s.last_30_days_pct == 100.0


def test_pct_backfilled_day_before_creation_counts():
    # Creado hoy, pero marcaste también ayer: la ventana empieza ayer
    s = stats([days_ago(0), days_ago(1)], created=TODAY)
    assert s.last_7_days_pct == 100.0
    assert s.current_streak == 2


def test_pct_created_today_nothing_done_is_zero():
    assert stats([], created=TODAY).last_7_days_pct == 0.0


def test_pct_weekly_target_and_cap():
    s = stats([days_ago(0), days_ago(2), days_ago(4)], THREE_A_WEEK)
    assert s.last_7_days_pct == 100.0
    s = stats([days_ago(n) for n in range(7)], THREE_A_WEEK)
    assert s.last_7_days_pct == 100.0  # no pasa de 100 %


def test_pct_weekly_partial():
    # 30 días con objetivo 3/semana -> se esperan 3*30/7 ≈ 12.86; hechos 6 -> 46.7 %
    s = stats([days_ago(n) for n in (0, 3, 6, 9, 12, 15)], THREE_A_WEEK)
    assert s.last_30_days_pct == pytest.approx(46.7)


def test_pct_rounds_half_to_even_like_python():
    # 1 de 16 días = 6,25 %: round() de Python va al par (6.2). El frontend
    # (stats.js) lo replica; tests/frontend/stats.test.js tiene el mismo caso.
    assert stats([days_ago(0)], created=days_ago(15)).last_30_days_pct == 6.2


# ---------- zona horaria ----------


def test_habit_start_uses_app_timezone():
    # 23:30 UTC del 24 de noviembre = 00:30 del 25 en Madrid (UTC+1 en invierno)
    habit = Habit(
        id="h1",
        name="Nocturno",
        created_at=datetime(2026, 11, 24, 23, 30, tzinfo=UTC),
    )
    done_today = checks(TODAY)  # TODAY es el 25

    madrid = compute_stats(habit, done_today, TODAY, "Europe/Madrid")
    # En Madrid el hábito empieza el 25: 1 día esperado y 1 hecho -> 100 %
    assert madrid.last_7_days_pct == 100.0

    utc = compute_stats(habit, done_today, TODAY, "UTC")
    # En UTC empezaría el 24: 2 días esperados y 1 hecho -> 50 %
    assert utc.last_7_days_pct == 50.0

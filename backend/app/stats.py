"""Cálculo de rachas y porcentajes.

Son funciones puras: reciben fechas y devuelven números, sin tocar disco ni
reloj (el "hoy" se pasa como parámetro). Por eso son fáciles de testear.

Reglas:

Hábitos diarios (daily)
  - Racha actual: días seguidos cumplidos hasta hoy.
  - Si hoy aún no está marcado, la racha NO se rompe: se cuenta hasta ayer
    (el día todavía no ha terminado).

Hábitos semanales (weekly, X días por semana)
  - Las semanas van de lunes a domingo.
  - Una semana está "cumplida" si tiene al menos X días marcados.
  - Racha actual: semanas seguidas cumplidas. La semana en curso suma si ya
    está cumplida; si no, no rompe la racha (aún hay tiempo).

Porcentajes (últimos 7 y 30 días)
  - Ventana que termina hoy, sin contar días anteriores al inicio del hábito
    (fecha de creación o el primer día marcado, lo que sea antes).
  - Hoy solo cuenta en el denominador si ya está hecho, por la misma razón
    que en las rachas.
  - Diario: días hechos / días de la ventana.
  - Semanal: días hechos / (X * días de la ventana / 7), máximo 100 %.
"""

from collections import Counter
from collections.abc import Iterable
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from .models import Check, Frequency, Habit, HabitStats

ONE_DAY = timedelta(days=1)
ONE_WEEK = timedelta(days=7)


def week_start(d: date) -> date:
    """Lunes de la semana de `d`."""
    return d - timedelta(days=d.weekday())


def done_dates(checks: Iterable[Check], today: date) -> set[date]:
    """Fechas marcadas como hechas, ignorando días futuros."""
    return {c.date for c in checks if c.done and c.date <= today}


# ---------- hábitos diarios ----------


def daily_current_streak(done: set[date], today: date) -> int:
    day = today if today in done else today - ONE_DAY
    streak = 0
    while day in done:
        streak += 1
        day -= ONE_DAY
    return streak


def daily_best_streak(done: set[date]) -> int:
    best = run = 0
    prev: date | None = None
    for d in sorted(done):
        run = run + 1 if prev is not None and d - prev == ONE_DAY else 1
        best = max(best, run)
        prev = d
    return best


# ---------- hábitos semanales ----------


def met_weeks(done: set[date], times_per_week: int) -> set[date]:
    """Lunes de las semanas en las que se llegó al objetivo."""
    per_week = Counter(week_start(d) for d in done)
    return {w for w, n in per_week.items() if n >= times_per_week}


def weekly_current_streak(done: set[date], times_per_week: int, today: date) -> int:
    met = met_weeks(done, times_per_week)
    week = week_start(today)
    if week not in met:
        week -= ONE_WEEK  # la semana en curso aún no está cumplida: no rompe
    streak = 0
    while week in met:
        streak += 1
        week -= ONE_WEEK
    return streak


def weekly_best_streak(done: set[date], times_per_week: int) -> int:
    best = run = 0
    prev: date | None = None
    for w in sorted(met_weeks(done, times_per_week)):
        run = run + 1 if prev is not None and w - prev == ONE_WEEK else 1
        best = max(best, run)
        prev = w
    return best


# ---------- porcentajes ----------


def completion_pct(
    done: set[date],
    frequency: Frequency,
    habit_start: date,
    today: date,
    window_days: int,
) -> float:
    start = max(today - timedelta(days=window_days - 1), habit_start)
    end = today if today in done else today - ONE_DAY
    if end < start:
        return 0.0

    days = (end - start).days + 1
    done_in_window = sum(1 for d in done if start <= d <= end)

    if frequency.type == "daily":
        expected = days
    else:
        expected = frequency.times_per_week * days / 7

    return round(min(done_in_window / expected, 1.0) * 100, 1)


# ---------- todo junto ----------


def compute_stats(
    habit: Habit, checks: Iterable[Check], today: date, timezone: str = "UTC"
) -> HabitStats:
    """`today` ya viene en la zona de la app; `timezone` es esa misma zona.

    created_at se guarda en UTC: un hábito creado a las 00:30 en Madrid tiene
    created_at del día anterior en UTC. Lo pasamos a la zona de la app para
    que su primer día coincida con el "hoy" que ve el usuario.
    """
    done = done_dates(checks, today)
    freq = habit.frequency
    created_local = habit.created_at.astimezone(ZoneInfo(timezone)).date()
    habit_start = min([created_local, *done])

    if freq.type == "daily":
        unit = "days"
        current = daily_current_streak(done, today)
        best = daily_best_streak(done)
    else:
        unit = "weeks"
        current = weekly_current_streak(done, freq.times_per_week, today)
        best = weekly_best_streak(done, freq.times_per_week)

    return HabitStats(
        habit_id=habit.id,
        streak_unit=unit,
        current_streak=current,
        best_streak=best,
        last_7_days_pct=completion_pct(done, freq, habit_start, today, 7),
        last_30_days_pct=completion_pct(done, freq, habit_start, today, 30),
        total_done=len(done),
    )

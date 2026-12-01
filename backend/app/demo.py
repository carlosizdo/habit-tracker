"""Datos de ejemplo para el modo demo.

Cada clic en "Probar demo" crea un usuario demo nuevo con ~6 semanas de
historial. Así cada visitante tiene su propia copia (nadie estropea la demo de
otro) y se borra sola pasadas DEMO_HOURS horas.

Los datos se generan de forma determinista (misma semilla) relativos a "hoy",
para que la demo siempre tenga rachas y un heatmap con buena pinta.
"""

import random
from datetime import UTC, date, datetime, time, timedelta

from .models import Check, Frequency, Habit
from .storage import Store

WEEKS = 6

# (nombre, emoji, color, frecuencia, probabilidad de cumplir un día, racha final en días)
DEMO_HABITS = [
    ("Leer 20 minutos", "📚", "#3b82f6", Frequency(type="daily"), 0.8, 6),
    ("Beber 2 L de agua", "💧", "#14b8a6", Frequency(type="daily"), 0.65, 2),
    ("Meditar", "🧘", "#a855f7", Frequency(type="daily"), 0.5, 11),
    ("Gimnasio", "💪", "#f97316", Frequency(type="weekly", times_per_week=3), None, 0),
]


def seed_demo_data(store: Store, user_id: str, today: date) -> None:
    rng = random.Random(2026)
    start = today - timedelta(weeks=WEEKS)
    created_at = datetime.combine(start, time(9, 0), tzinfo=UTC)

    for offset, (name, emoji, color, frequency, probability, final_streak) in enumerate(
        DEMO_HABITS
    ):
        habit = store.save_habit(
            Habit(
                name=name,
                emoji=emoji,
                color=color,
                frequency=frequency,
                user_id=user_id,
                created_at=created_at + timedelta(minutes=offset),
            )
        )

        # Hoy se deja sin marcar: así quien prueba la demo puede marcarlo él
        day = start
        while day < today:
            days_left = (today - day).days
            if frequency.type == "weekly":
                # Lunes, miércoles y viernes; las 3 últimas semanas sin fallos (racha visible)
                streak_zone = days_left <= 21 + today.weekday()
                done = day.weekday() in (0, 2, 4) and (streak_zone or rng.random() < 0.7)
            elif days_left <= final_streak:
                done = True  # los últimos días seguidos: racha actual visible
            elif days_left == final_streak + 1:
                done = False  # el día que rompió la racha anterior
            else:
                done = rng.random() < probability
            if done:
                store.set_check(Check(habit_id=habit.id, date=day, done=True))
            day += timedelta(days=1)

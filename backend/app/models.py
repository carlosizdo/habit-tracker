"""Modelos de datos (Pydantic).

- Habit: un hábito que quieres seguir.
- Check: el registro de un día concreto para un hábito (hecho / no hecho).

Los modelos *Create* / *Update* son lo que recibe la API; Habit y Check
son lo que se guarda en los JSON.
"""

from datetime import date as Date
from datetime import datetime, timezone
from typing import Literal, Self
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator


class Frequency(BaseModel):
    """Con qué frecuencia quieres cumplir el hábito.

    - daily: todos los días.
    - weekly: `times_per_week` días por semana (1-7), los que tú elijas.
    """

    type: Literal["daily", "weekly"]
    times_per_week: int | None = Field(default=None, ge=1, le=7)

    @model_validator(mode="after")
    def check_times_per_week(self) -> Self:
        if self.type == "weekly" and self.times_per_week is None:
            raise ValueError("weekly necesita times_per_week (1-7)")
        if self.type == "daily" and self.times_per_week is not None:
            raise ValueError("daily no admite times_per_week")
        return self


class HabitBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    emoji: str | None = Field(default=None, max_length=8)
    color: str = Field(default="#22c55e", pattern=r"^#[0-9a-fA-F]{6}$")
    frequency: Frequency = Field(default_factory=lambda: Frequency(type="daily"))


class HabitCreate(HabitBase):
    """Cuerpo de POST /habits."""


class HabitUpdate(BaseModel):
    """Cuerpo de PATCH /habits/{id}: todos los campos son opcionales."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    emoji: str | None = Field(default=None, max_length=8)
    color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    frequency: Frequency | None = None


class Habit(HabitBase):
    id: str = Field(default_factory=lambda: uuid4().hex)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    archived: bool = False


class Check(BaseModel):
    habit_id: str
    date: Date
    done: bool


class HabitStats(BaseModel):
    """Estadísticas de un hábito (respuesta de GET /habits/{id}/stats)."""

    habit_id: str
    streak_unit: Literal["days", "weeks"]
    current_streak: int
    best_streak: int
    last_7_days_pct: float
    last_30_days_pct: float
    total_done: int

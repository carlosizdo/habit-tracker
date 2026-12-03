"""Modelos de datos (Pydantic).

- Habit: un hábito que quieres seguir.
- Check: el registro de un día concreto para un hábito (hecho / no hecho).
- User: una cuenta (email + hash de la contraseña). Cada hábito es de un usuario.

Los modelos *Create* / *Update* son lo que recibe la API; Habit y Check
son lo que se guarda en los JSON.
"""

from datetime import UTC, datetime
from datetime import date as Date
from typing import Literal, Self
from uuid import uuid4

from pydantic import BaseModel, EmailStr, Field, model_validator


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


class HabitOut(HabitBase):
    """Lo que devuelve la API: el hábito sin el dueño (user_id es interno)."""

    id: str = Field(default_factory=lambda: uuid4().hex)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    archived: bool = False


class Habit(HabitOut):
    """Lo que se guarda: incluye el dueño. None = hábito anterior a los usuarios."""

    user_id: str | None = None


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


# ---------- usuarios ----------


class User(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex)
    email: str  # siempre en minúsculas
    password_hash: str
    is_demo: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    # Se incrementa para invalidar todas las sesiones (ver security.py)
    token_version: int = 0


class Credentials(BaseModel):
    """Cuerpo de POST /auth/register: se valida el formato del email."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginBody(BaseModel):
    """Cuerpo de POST /auth/login: basta con que coincida, no se valida el formato."""

    email: str = Field(max_length=320)
    password: str = Field(max_length=128)


class ChangePasswordBody(BaseModel):
    """Cuerpo de POST /auth/password."""

    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class DeleteAccountBody(BaseModel):
    """Cuerpo de DELETE /auth/me. Las cuentas demo no tienen contraseña."""

    password: str | None = Field(default=None, max_length=128)


class UserPublic(BaseModel):
    id: str
    email: str
    is_demo: bool


class AuthResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: datetime
    user: UserPublic


class ImportBody(BaseModel):
    """Cuerpo de POST /auth/me/import: lo mismo que devuelve /auth/me/export
    (o el modo sin cuenta del frontend). Los demás campos se ignoran."""

    habits: list[HabitOut] = Field(max_length=500)
    checks: list[Check] = Field(max_length=50_000)

    @model_validator(mode="after")
    def check_references(self) -> Self:
        ids = [h.id for h in self.habits]
        if len(ids) != len(set(ids)):
            raise ValueError("Hay hábitos con el mismo id")
        known = set(ids)
        if any(c.habit_id not in known for c in self.checks):
            raise ValueError("Hay checks de hábitos que no vienen en la importación")
        days = [(c.habit_id, c.date) for c in self.checks]
        if len(days) != len(set(days)):
            raise ValueError("Hay checks repetidos (mismo hábito y día)")
        return self


class ImportResult(BaseModel):
    habits: int
    checks: int
    # id que mandó el cliente -> id nuevo (p. ej. para mover sus recordatorios)
    ids: dict[str, str]


class AccountInfo(BaseModel):
    id: str
    email: str
    is_demo: bool
    created_at: datetime


class AccountExport(BaseModel):
    """Respuesta de GET /auth/me/export: todos tus datos (derecho de acceso y
    portabilidad del RGPD). Nunca incluye el hash de la contraseña."""

    format_version: Literal[1] = 1
    exported_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    user: AccountInfo
    habits: list[HabitOut]
    checks: list[Check]

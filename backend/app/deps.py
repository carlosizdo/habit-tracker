"""Dependencias de FastAPI compartidas por los routers."""

import secrets
from datetime import date

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import Settings
from .models import Habit
from .storage import JsonStore

bearer = HTTPBearer(auto_error=False)


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_store(request: Request) -> JsonStore:
    return request.app.state.store


def require_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    settings: Settings = Depends(get_settings),
) -> None:
    # compare_digest tarda lo mismo acierte o no: evita ataques por tiempo
    if credentials is None or not secrets.compare_digest(
        credentials.credentials, settings.api_token
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o ausente",
            headers={"WWW-Authenticate": "Bearer"},
        )


def resolve_today(today: date | None, settings: Settings) -> date:
    """El frontend puede mandar su fecha local; si no, se usa APP_TIMEZONE."""
    return today or settings.today()


def get_habit_or_404(habit_id: str, store: JsonStore = Depends(get_store)) -> Habit:
    habit = store.get_habit(habit_id)
    if habit is None:
        raise HTTPException(status_code=404, detail="Hábito no encontrado")
    return habit

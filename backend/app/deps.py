"""Dependencias de FastAPI compartidas por los routers."""

import secrets
from datetime import date

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import Settings
from .models import Habit
from .storage import Store

bearer = HTTPBearer(auto_error=False)


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_store(request: Request) -> Store:
    return request.app.state.store


def client_ip(request: Request) -> str:
    """IP del cliente. En Render, uvicorn la toma de X-Forwarded-For (--proxy-headers)."""
    return request.client.host if request.client else "desconocida"


def _too_many(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=detail,
        headers={"Retry-After": "60"},
    )


def require_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    settings: Settings = Depends(get_settings),
) -> None:
    ip = client_ip(request)
    state = request.app.state

    # Demasiados tokens incorrectos desde esta IP: ni siquiera comprobamos el token
    if state.auth_limiter.is_full(ip):
        raise _too_many("Demasiados intentos con token incorrecto. Espera un minuto.")

    # compare_digest tarda lo mismo acierte o no: evita ataques por tiempo
    if credentials is None or not secrets.compare_digest(
        credentials.credentials, settings.api_token
    ):
        state.auth_limiter.hit(ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o ausente",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not state.rate_limiter.hit(ip):
        raise _too_many("Demasiadas peticiones. Espera un minuto.")


def resolve_today(today: date | None, settings: Settings) -> date:
    """El frontend puede mandar su fecha local; si no, se usa APP_TIMEZONE."""
    return today or settings.today()


def get_habit_or_404(habit_id: str, store: Store = Depends(get_store)) -> Habit:
    habit = store.get_habit(habit_id)
    if habit is None:
        raise HTTPException(status_code=404, detail="Hábito no encontrado")
    return habit

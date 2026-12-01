"""Registro, inicio de sesión y usuario actual."""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status

from ..config import Settings
from ..deps import (
    check_auth_failures,
    client_ip,
    get_current_user,
    get_settings,
    get_store,
    too_many,
    unauthorized,
)
from ..models import AuthResponse, Credentials, User, UserPublic
from ..security import create_access_token, hash_password, verify_password
from ..storage import Store
from ..storage.base import EmailAlreadyRegistered

router = APIRouter(prefix="/auth", tags=["auth"])


def auth_response(
    user: User, settings: Settings, expires_in: timedelta | None = None
) -> AuthResponse:
    token, expires_at = create_access_token(
        user.id, settings.jwt_secret, expires_in or timedelta(days=settings.jwt_expire_days)
    )
    return AuthResponse(
        access_token=token,
        expires_at=expires_at,
        user=UserPublic(id=user.id, email=user.email, is_demo=user.is_demo),
    )


def limit_signups(request: Request) -> None:
    """Pocos registros/demos por minuto e IP: evita llenar la base de datos."""
    if not request.app.state.signup_limiter.hit(client_ip(request)):
        raise too_many("Demasiadas cuentas nuevas desde esta conexión. Espera un minuto.")


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_signups)],
)
def register(
    body: Credentials,
    settings: Settings = Depends(get_settings),
    store: Store = Depends(get_store),
):
    user = User(email=body.email.lower(), password_hash=hash_password(body.password))
    try:
        user = store.create_user(user)
    except EmailAlreadyRegistered as e:
        raise HTTPException(status_code=409, detail="Ya existe una cuenta con ese email") from e
    return auth_response(user, settings)


@router.post("/login", response_model=AuthResponse)
def login(
    body: Credentials,
    request: Request,
    settings: Settings = Depends(get_settings),
    store: Store = Depends(get_store),
):
    ip = check_auth_failures(request)
    user = store.get_user_by_email(body.email)
    # verify_password tarda lo mismo aunque el usuario no exista (no revela emails)
    if not verify_password(body.password, user.password_hash if user else None):
        request.app.state.auth_limiter.hit(ip)
        raise unauthorized("Email o contraseña incorrectos")
    return auth_response(user, settings)


@router.get("/me", response_model=UserPublic)
def me(user: User = Depends(get_current_user)):
    return UserPublic(id=user.id, email=user.email, is_demo=user.is_demo)

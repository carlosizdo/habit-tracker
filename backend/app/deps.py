"""Dependencias de FastAPI compartidas por los routers."""

from datetime import date

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import Settings
from .models import Habit, User
from .security import decode_access_token
from .storage import Store

bearer = HTTPBearer(auto_error=False)


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_store(request: Request) -> Store:
    return request.app.state.store


def client_ip(request: Request) -> str:
    """IP del cliente para el límite de peticiones.

    No se usa X-Forwarded-For: el cliente puede escribir lo que quiera al
    principio de esa lista (medido en Render: llega como
    "<lo que mande el cliente>, IP real, IP de Cloudflare, IP interna").
    Detrás de un proxy de confianza se lee CLIENT_IP_HEADER, una cabecera que
    el proxy sobrescribe siempre; sin proxy, la IP de la conexión TCP.
    """
    header = request.app.state.settings.client_ip_header
    if header and (value := request.headers.get(header, "").strip()):
        return value
    return request.client.host if request.client else "desconocida"


def too_many(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=detail,
        headers={"Retry-After": "60"},
    )


def unauthorized(detail: str = "Sesión no válida o caducada") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def check_auth_failures(request: Request) -> str:
    """Corta con 429 a la IP que acumula demasiados fallos. Devuelve la IP."""
    ip = client_ip(request)
    if request.app.state.auth_limiter.is_full(ip):
        raise too_many("Demasiados intentos fallidos. Espera un minuto.")
    return ip


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    settings: Settings = Depends(get_settings),
    store: Store = Depends(get_store),
) -> User:
    ip = check_auth_failures(request)

    token = credentials.credentials if credentials else None
    claims = decode_access_token(token, settings.jwt_secret) if token else None
    user = store.get_user(claims[0]) if claims else None
    if user is None or claims[1] != user.token_version:
        # Token ausente, mal firmado, caducado, de un usuario que ya no existe
        # o revocado (cambio de contraseña / cerrar sesión en todos lados)
        request.app.state.auth_limiter.hit(ip)
        raise unauthorized()

    if not request.app.state.rate_limiter.hit(ip):
        raise too_many("Demasiadas peticiones. Espera un minuto.")
    return user


def resolve_today(today: date | None, settings: Settings) -> date:
    """El frontend puede mandar su fecha local; si no, se usa APP_TIMEZONE."""
    return today or settings.today()


def get_habit_or_404(
    habit_id: str,
    user: User = Depends(get_current_user),
    store: Store = Depends(get_store),
) -> Habit:
    # 404 (y no 403) también si es de otro usuario: no revelamos que existe
    habit = store.get_habit(user.id, habit_id)
    if habit is None:
        raise HTTPException(status_code=404, detail="Hábito no encontrado")
    return habit

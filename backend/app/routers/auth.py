"""Registro, inicio de sesión, modo demo y usuario actual."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from ..config import Settings
from ..demo import seed_demo_data
from ..deps import (
    check_auth_failures,
    client_ip,
    get_current_user,
    get_settings,
    get_store,
    too_many,
    unauthorized,
)
from ..models import (
    AccountExport,
    AccountInfo,
    AuthResponse,
    ChangePasswordBody,
    Credentials,
    DeleteAccountBody,
    Habit,
    HabitOut,
    ImportBody,
    ImportResult,
    LoginBody,
    User,
    UserPublic,
)
from ..security import UNUSABLE_PASSWORD, create_access_token, hash_password, verify_password
from ..storage import Store
from ..storage.base import EmailAlreadyRegistered

router = APIRouter(prefix="/auth", tags=["auth"])


def auth_response(
    user: User, settings: Settings, expires_in: timedelta | None = None
) -> AuthResponse:
    token, expires_at = create_access_token(
        user.id,
        settings.jwt_secret,
        expires_in or timedelta(days=settings.jwt_expire_days),
        version=user.token_version,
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
    body: LoginBody,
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


@router.post(
    "/demo",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_signups)],
)
def demo(settings: Settings = Depends(get_settings), store: Store = Depends(get_store)):
    """Crea un usuario demo temporal con datos de ejemplo y devuelve su sesión."""
    lifetime = timedelta(hours=settings.demo_hours)
    store.delete_demo_users_created_before(datetime.now(UTC) - lifetime)

    # Límite global: aunque lleguen desde muchas IPs, la base de datos
    # gratuita no se llena de demos
    if store.count_demo_users() >= settings.max_active_demos:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Ahora mismo hay demasiadas demos activas. Prueba más tarde o crea una cuenta.",
            headers={"Retry-After": "3600"},
        )

    user = store.create_user(
        User(
            # .invalid es un dominio reservado: nunca será un email real
            email=f"demo-{uuid4().hex[:12]}@demo.invalid",
            password_hash=UNUSABLE_PASSWORD,  # no se puede entrar con contraseña
            is_demo=True,
        )
    )
    seed_demo_data(store, user.id, settings.today())
    # La sesión demo dura lo mismo que el usuario demo
    return auth_response(user, settings, expires_in=lifetime)


@router.get("/me", response_model=UserPublic)
def me(user: User = Depends(get_current_user)):
    return UserPublic(id=user.id, email=user.email, is_demo=user.is_demo)


def require_password(request: Request, user: User, password: str) -> None:
    """403 si la contraseña no es la de `user`. Los fallos cuentan para el
    límite de intentos, igual que en el login. 403 y no 401: la sesión sigue
    siendo válida y el frontend no debe cerrarla."""
    ip = check_auth_failures(request)
    if not verify_password(password, user.password_hash):
        request.app.state.auth_limiter.hit(ip)
        raise HTTPException(status_code=403, detail="Contraseña incorrecta")


@router.post("/password", response_model=AuthResponse)
def change_password(
    body: ChangePasswordBody,
    request: Request,
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    store: Store = Depends(get_store),
):
    """Cambia la contraseña y cierra todas las demás sesiones.

    Devuelve un token nuevo para que este dispositivo siga dentro.
    """
    if user.is_demo:
        raise HTTPException(status_code=403, detail="Las cuentas demo no tienen contraseña")
    require_password(request, user, body.current_password)
    version = store.revoke_sessions(user.id, new_password_hash=hash_password(body.new_password))
    if version is None:  # borrada mientras tanto
        raise unauthorized()
    return auth_response(user.model_copy(update={"token_version": version}), settings)


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
def logout_all(user: User = Depends(get_current_user), store: Store = Depends(get_store)):
    """Cierra la sesión en todos los dispositivos, también en este."""
    store.revoke_sessions(user.id)


@router.get("/me/export", response_model=AccountExport)
def export_account(
    response: Response,
    user: User = Depends(get_current_user),
    store: Store = Depends(get_store),
):
    """Todos los datos de la cuenta en JSON, incluidos los hábitos archivados."""
    data = AccountExport(
        user=AccountInfo(**user.model_dump(include={"id", "email", "is_demo", "created_at"})),
        habits=[HabitOut(**h.model_dump()) for h in store.list_habits(user.id, True)],
        checks=store.list_checks(user.id),
    )
    filename = f"habitos-{data.exported_at:%Y-%m-%d}.json"
    response.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return data


@router.post("/me/import", response_model=ImportResult, status_code=status.HTTP_201_CREATED)
def import_account_data(
    body: ImportBody,
    user: User = Depends(get_current_user),
    store: Store = Depends(get_store),
):
    """Añade a la cuenta los hábitos y checks recibidos (p. ej. los del modo
    sin cuenta del móvil, o un JSON exportado). Se suman a los que ya hay.

    Cada hábito recibe un id nuevo generado aquí: si se conservara el que
    manda el cliente, podría coincidir con el de un hábito de otro usuario.
    """
    new_ids = {h.id: uuid4().hex for h in body.habits}
    habits = [
        Habit(**h.model_dump(exclude={"id"}), id=new_ids[h.id], user_id=user.id)
        for h in body.habits
    ]
    checks = [c.model_copy(update={"habit_id": new_ids[c.habit_id]}) for c in body.checks]
    store.import_data(habits, checks)
    return ImportResult(habits=len(habits), checks=len(checks), ids=new_ids)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    request: Request,
    body: DeleteAccountBody | None = None,
    user: User = Depends(get_current_user),
    store: Store = Depends(get_store),
):
    """Borra la cuenta y todos sus datos (derecho de supresión del RGPD).

    Pide la contraseña para que un token robado no baste para borrarla. Las
    demo no tienen contraseña: se borran sin ella. Una contraseña incorrecta
    devuelve 403 (no 401): la sesión sigue siendo válida.
    """
    if not user.is_demo:
        require_password(request, user, (body and body.password) or "")
    store.delete_user(user.id)

"""Contraseñas (argon2) y tokens de acceso (JWT).

- argon2id es el algoritmo recomendado por OWASP para guardar contraseñas:
  lento a propósito y con sal aleatoria, así que un volcado de la base de datos
  no permite recuperar las contraseñas.
- El JWT lleva el id del usuario (`sub`), una caducidad (`exp`) y la versión de
  sesiones del usuario (`ver`), firmados con JWT_SECRET (HS256). La API no
  guarda sesiones: verifica la firma y que `ver` coincida con
  users.token_version. Al incrementarla (cambio de contraseña, "cerrar sesión
  en todos los dispositivos") todos los tokens anteriores dejan de valer.
"""

import contextlib
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_hasher = PasswordHasher()

# Hash de una contraseña cualquiera. Si el email no existe, se verifica contra
# este hash igualmente: así el login tarda lo mismo exista o no el usuario y no
# se puede averiguar qué emails están registrados midiendo el tiempo.
_DUMMY_HASH = _hasher.hash("contraseña-que-nadie-usa")

# Los usuarios demo no tienen contraseña: este valor nunca verifica
UNUSABLE_PASSWORD = "!"

ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    """None (email inexistente) o UNUSABLE_PASSWORD (demo) nunca verifican,
    pero tardan lo mismo que una contraseña real."""
    if not password_hash or password_hash == UNUSABLE_PASSWORD:
        _burn_verify_time(password)
        return False
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def _burn_verify_time(password: str) -> None:
    with contextlib.suppress(VerificationError):
        _hasher.verify(_DUMMY_HASH, password)


def create_access_token(
    user_id: str, secret: str, expires_in: timedelta, version: int = 0
) -> tuple[str, datetime]:
    expires_at = datetime.now(UTC) + expires_in
    payload = {"sub": user_id, "ver": version, "exp": expires_at, "iat": datetime.now(UTC)}
    return jwt.encode(payload, secret, algorithm=ALGORITHM), expires_at


def decode_access_token(token: str, secret: str) -> tuple[str, int] | None:
    """(id del usuario, versión) si el token es válido y no ha caducado.

    Los tokens anteriores a token_version no llevan `ver`: cuentan como 0.
    """
    try:
        payload = jwt.decode(
            token, secret, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]}
        )
    except jwt.PyJWTError:
        return None
    version = payload.get("ver", 0)
    if not isinstance(version, int):
        return None
    return payload["sub"], version

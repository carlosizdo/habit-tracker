"""Comandos de administración.

Borrar los usuarios demo caducados (también se borran solos al crear una demo):

    DATABASE_URL='postgresql://...' python -m app.manage purge-demos
    python -m app.manage purge-demos --hours 1   # los de más de 1 hora

Asignar los hábitos que existían antes de los usuarios (user_id vacío) a una
cuenta ya registrada:

    # Producción (Neon): la cadena de conexión solo en tu terminal
    DATABASE_URL='postgresql://...' python -m app.manage claim-habits --email tu@email.com

    # Local (JSON en data/)
    python -m app.manage claim-habits --email tu@email.com
"""

import argparse
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .storage import make_store


def claim_habits(email: str) -> int:
    store = _store()
    try:
        user = store.get_user_by_email(email)
        if user is None:
            sys.exit(f"No hay ninguna cuenta con el email {email}. Regístrate primero en la app.")
        if user.is_demo:
            sys.exit("No se pueden asignar hábitos a un usuario demo.")
        count = store.claim_orphan_habits(user.id)
    finally:
        store.close()
    print(f"Asignados {count} hábitos a {user.email}.")
    return count


def purge_demos(hours: float = 24) -> int:
    store = _store()
    try:
        count = store.delete_demo_users_created_before(datetime.now(UTC) - timedelta(hours=hours))
    finally:
        store.close()
    print(f"Borrados {count} usuarios demo de más de {hours:g} h.")
    return count


def _store():
    return make_store(
        os.environ.get("DATABASE_URL") or None, Path(os.environ.get("DATA_DIR", "data"))
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m app.manage", description=__doc__.splitlines()[0]
    )
    commands = parser.add_subparsers(dest="command", required=True)
    claim = commands.add_parser("claim-habits", help="asigna los hábitos sin dueño a un usuario")
    claim.add_argument("--email", required=True)
    purge = commands.add_parser("purge-demos", help="borra los usuarios demo caducados")
    purge.add_argument("--hours", type=float, default=24, help="antigüedad mínima (24)")

    args = parser.parse_args(argv)
    if args.command == "claim-habits":
        claim_habits(args.email)
    elif args.command == "purge-demos":
        purge_demos(args.hours)


if __name__ == "__main__":
    main()

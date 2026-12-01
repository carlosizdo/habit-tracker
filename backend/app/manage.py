"""Comandos de administración.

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
from pathlib import Path

from .storage import make_store


def claim_habits(email: str) -> int:
    store = make_store(
        os.environ.get("DATABASE_URL") or None, Path(os.environ.get("DATA_DIR", "data"))
    )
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


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m app.manage", description=__doc__.splitlines()[0]
    )
    commands = parser.add_subparsers(dest="command", required=True)
    claim = commands.add_parser("claim-habits", help="asigna los hábitos sin dueño a un usuario")
    claim.add_argument("--email", required=True)

    args = parser.parse_args(argv)
    if args.command == "claim-habits":
        claim_habits(args.email)


if __name__ == "__main__":
    main()

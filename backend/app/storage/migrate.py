"""Migraciones de Postgres: ficheros SQL numerados + tabla schema_version.

Cada fichero de `migrations/` se llama NNNN_descripcion.sql y se aplica una
sola vez, en orden. La tabla schema_version guarda cuáles se aplicaron.

- Todas las pendientes se aplican en UNA transacción: si una falla, no se
  aplica ninguna y la base de datos queda como estaba.
- pg_advisory_xact_lock evita que dos procesos (p. ej. dos arranques) las
  apliquen a la vez. Es un lock de transacción, compatible con el pooler de
  Neon (PgBouncer), que no admite locks de sesión.

Se ejecutan solas al arrancar la API (PostgresStore). A mano:
    DATABASE_URL=postgresql://... python -m app.storage.migrate
"""

import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import psycopg

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
LOCK_ID = 727_001  # número arbitrario que identifica "migraciones de habit-tracker"
FILENAME = re.compile(r"^(\d{4})_([a-z0-9_]+)\.sql$")


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    path: Path


def discover(directory: Path = MIGRATIONS_DIR) -> list[Migration]:
    migrations = []
    for path in sorted(directory.glob("*.sql")):
        match = FILENAME.match(path.name)
        if not match:
            raise ValueError(f"Nombre de migración no válido: {path.name}")
        migrations.append(Migration(int(match[1]), match[2], path))

    versions = [m.version for m in migrations]
    if len(versions) != len(set(versions)):
        raise ValueError("Hay dos migraciones con el mismo número")
    return migrations


def migrate(conn: psycopg.Connection, directory: Path = MIGRATIONS_DIR) -> list[int]:
    """Aplica las migraciones pendientes. Devuelve los números aplicados."""
    applied_now = []
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_version (
                version     INTEGER PRIMARY KEY,
                name        TEXT NOT NULL,
                applied_at  TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        rows = conn.execute("SELECT version FROM schema_version").fetchall()
        done = {row["version"] if isinstance(row, dict) else row[0] for row in rows}

        for migration in discover(directory):
            if migration.version in done:
                continue
            # Sin parámetros, psycopg usa el protocolo simple: admite varias sentencias
            conn.execute(migration.path.read_text(encoding="utf-8"))
            conn.execute(
                "INSERT INTO schema_version (version, name) VALUES (%s, %s)",
                (migration.version, migration.name),
            )
            applied_now.append(migration.version)
    return applied_now


def main() -> None:
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("Falta DATABASE_URL")
    with psycopg.connect(url, prepare_threshold=None) as conn:
        applied = migrate(conn)
    print(f"Migraciones aplicadas: {applied or 'ninguna (todo al día)'}")


if __name__ == "__main__":
    main()

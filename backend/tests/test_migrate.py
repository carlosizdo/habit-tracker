"""Tests de las migraciones. Cada test trabaja en un schema de Postgres propio,
así parte de una base de datos vacía sin tocar la de los demás tests."""

import uuid

import pytest

from app.storage.migrate import discover, migrate
from tests.conftest import PG_URL, require_postgres


def test_migration_files_are_numbered_and_unique():
    migrations = discover()
    versions = [m.version for m in migrations]
    assert versions == sorted(versions)
    assert versions[0] == 1


def test_bad_migration_name_is_rejected(tmp_path):
    (tmp_path / "1_sin_ceros.sql").write_text("SELECT 1;")
    with pytest.raises(ValueError):
        discover(tmp_path)


@pytest.fixture
def empty_schema():
    require_postgres()
    import psycopg
    from psycopg.rows import dict_row

    schema = f"test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(PG_URL, row_factory=dict_row, autocommit=True) as conn:
        conn.execute(f"CREATE SCHEMA {schema}")
        conn.execute(f"SET search_path TO {schema}")
        yield conn
        conn.execute(f"DROP SCHEMA {schema} CASCADE")


def test_migrate_from_zero_creates_tables_and_is_idempotent(empty_schema):
    conn = empty_schema
    applied = migrate(conn)
    assert applied == [m.version for m in discover()]

    tables = {
        r["table_name"]
        for r in conn.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema()"
        )
    }
    assert {"habits", "checks", "schema_version"} <= tables

    assert migrate(conn) == []  # segunda vez: nada pendiente


def test_failed_migration_rolls_back_everything(empty_schema, tmp_path):
    conn = empty_schema
    (tmp_path / "0001_ok.sql").write_text("CREATE TABLE uno (id INT);")
    (tmp_path / "0002_rota.sql").write_text("CREATE TABLE dos (id INT); SELECT * FROM no_existe;")

    with pytest.raises(Exception):  # noqa: B017 (cualquier error de Postgres)
        migrate(conn, tmp_path)

    # Ni la 0001 ni la 0002 quedan aplicadas
    exists = conn.execute("SELECT to_regclass('uno') AS t").fetchone()["t"]
    assert exists is None
    assert conn.execute("SELECT to_regclass('schema_version') AS t").fetchone()["t"] is None


def test_existing_database_without_schema_version_is_adopted(empty_schema):
    """Caso de producción: las tablas ya existían antes de las migraciones."""
    conn = empty_schema
    conn.execute(
        "CREATE TABLE habits (id TEXT PRIMARY KEY, name TEXT NOT NULL, emoji TEXT,"
        " color TEXT NOT NULL, frequency_type TEXT NOT NULL, times_per_week SMALLINT,"
        " created_at TIMESTAMPTZ NOT NULL, archived BOOLEAN NOT NULL DEFAULT FALSE)"
    )
    conn.execute("INSERT INTO habits VALUES ('h1', 'Leer', NULL, '#22c55e', 'daily', NULL, now())")

    migrate(conn)

    # Los datos existentes sobreviven
    assert conn.execute("SELECT name FROM habits").fetchone()["name"] == "Leer"


def test_users_created_before_0003_get_token_version_zero(empty_schema, tmp_path):
    """Los usuarios que ya existían conservan sus sesiones (token sin versión = 0)."""
    conn = empty_schema
    for m in discover():
        if m.version < 3:
            (tmp_path / m.path.name).write_text(m.path.read_text())
    migrate(conn, tmp_path)
    conn.execute(
        "INSERT INTO users (id, email, password_hash, created_at)"
        " VALUES ('u1', 'a@b.c', 'x', now())"
    )

    migrate(conn)  # aplica la 0003
    assert conn.execute("SELECT token_version FROM users").fetchone()["token_version"] == 0

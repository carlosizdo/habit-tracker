"""Fixtures compartidas.

El fixture `store` hace que cada test que lo use se ejecute dos veces:
con JsonStore y con PostgresStore. Así se comprueba que las dos
implementaciones se comportan igual.

En local, los tests de Postgres se saltan si no hay TEST_DATABASE_URL
(en CI fallan, para que nunca se salten sin darnos cuenta). Por ejemplo:
    TEST_DATABASE_URL=postgresql://localhost:5432/habits_test pytest
¡Ojo! Esa base de datos se vacía en cada test: no uses la de producción.
"""

import os

import pytest

from app.models import User
from app.storage import JsonStore

PG_URL = os.environ.get("TEST_DATABASE_URL")


def require_postgres() -> None:
    """Salta el test si no hay Postgres (en local) o falla (en CI)."""
    if not PG_URL:
        # En CI (GitHub define CI=true) es un error: allí siempre hay Postgres
        if os.environ.get("CI"):
            pytest.fail("TEST_DATABASE_URL no definida en CI")
        pytest.skip("TEST_DATABASE_URL no definida")


@pytest.fixture(params=["json", "postgres"])
def store(request, tmp_path):
    if request.param == "json":
        yield JsonStore(tmp_path)
        return

    require_postgres()

    from app.storage.postgres_store import PostgresStore

    pg = PostgresStore(PG_URL)
    with pg.pool.connection() as conn:
        conn.execute("TRUNCATE users, habits, checks")
    yield pg
    pg.close()


@pytest.fixture
def make_user(store):
    """Crea usuarios en el store del test: make_user("ana@ejemplo.com")."""

    def _make(email: str = "ana@ejemplo.com", **extra) -> User:
        return store.create_user(User(email=email, password_hash="x", **extra))

    return _make

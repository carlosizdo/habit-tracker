from .base import Store
from .json_store import JsonStore

__all__ = ["JsonStore", "Store", "make_store"]


def make_store(database_url: str | None, data_dir) -> Store:
    """Postgres si hay DATABASE_URL; si no, ficheros JSON en data_dir."""
    if database_url:
        # Import diferido: en local con JSON no hace falta tener psycopg
        from .postgres_store import PostgresStore

        return PostgresStore(database_url)
    return JsonStore(data_dir)

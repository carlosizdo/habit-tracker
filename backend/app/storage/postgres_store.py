"""Almacenamiento en Postgres (producción: Neon, plan gratuito).

- Usa un pool de conexiones (psycopg_pool) para no abrir una conexión nueva
  en cada petición.
- Las tablas se crean al arrancar si no existen (CREATE TABLE IF NOT EXISTS).
  Para un proyecto pequeño basta; en uno grande usarías migraciones (Alembic).
- ON DELETE CASCADE: al borrar un hábito, Postgres borra sus checks.
- La clave primaria (habit_id, date) garantiza un solo check por día, y
  ON CONFLICT ... DO UPDATE lo reemplaza (un "upsert").
"""

from datetime import date, timezone

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from ..models import Check, Frequency, Habit
from .base import Store

SCHEMA = """
CREATE TABLE IF NOT EXISTS habits (
    id              TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    emoji           TEXT,
    color           TEXT NOT NULL,
    frequency_type  TEXT NOT NULL CHECK (frequency_type IN ('daily', 'weekly')),
    times_per_week  SMALLINT CHECK (times_per_week BETWEEN 1 AND 7),
    created_at      TIMESTAMPTZ NOT NULL,
    archived        BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS checks (
    habit_id  TEXT NOT NULL REFERENCES habits(id) ON DELETE CASCADE,
    date      DATE NOT NULL,
    done      BOOLEAN NOT NULL,
    PRIMARY KEY (habit_id, date)
);

CREATE INDEX IF NOT EXISTS checks_date_idx ON checks (date);
"""

HABIT_COLUMNS = "id, name, emoji, color, frequency_type, times_per_week, created_at, archived"


def _row_to_habit(row: dict) -> Habit:
    return Habit(
        id=row["id"],
        name=row["name"],
        emoji=row["emoji"],
        color=row["color"],
        frequency=Frequency(type=row["frequency_type"], times_per_week=row["times_per_week"]),
        # Postgres devuelve TIMESTAMPTZ en la zona de la sesión: lo pasamos a UTC
        # para responder igual que JsonStore
        created_at=row["created_at"].astimezone(timezone.utc),
        archived=row["archived"],
    )


class PostgresStore(Store):
    def __init__(self, database_url: str, min_size: int = 1, max_size: int = 5):
        # Neon cierra conexiones inactivas: check_connection las valida antes de usarlas.
        # prepare_threshold=None desactiva los "prepared statements" de psycopg, que
        # fallan si la URL de Neon pasa por su pooler (PgBouncer, "-pooler" en el host).
        self.pool = ConnectionPool(
            database_url,
            min_size=min_size,
            max_size=max_size,
            kwargs={"row_factory": dict_row, "prepare_threshold": None},
            check=ConnectionPool.check_connection,
            open=True,
        )
        with self.pool.connection() as conn:
            conn.execute(SCHEMA)

    def close(self) -> None:
        self.pool.close()

    # ---------- hábitos ----------

    def list_habits(self, include_archived: bool = False) -> list[Habit]:
        sql = f"SELECT {HABIT_COLUMNS} FROM habits"
        if not include_archived:
            sql += " WHERE NOT archived"
        sql += " ORDER BY created_at"
        with self.pool.connection() as conn:
            return [_row_to_habit(r) for r in conn.execute(sql).fetchall()]

    def get_habit(self, habit_id: str) -> Habit | None:
        with self.pool.connection() as conn:
            row = conn.execute(
                f"SELECT {HABIT_COLUMNS} FROM habits WHERE id = %s", (habit_id,)
            ).fetchone()
        return _row_to_habit(row) if row else None

    def save_habit(self, habit: Habit) -> Habit:
        with self.pool.connection() as conn:
            conn.execute(
                f"""
                INSERT INTO habits ({HABIT_COLUMNS})
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    name = EXCLUDED.name,
                    emoji = EXCLUDED.emoji,
                    color = EXCLUDED.color,
                    frequency_type = EXCLUDED.frequency_type,
                    times_per_week = EXCLUDED.times_per_week,
                    archived = EXCLUDED.archived
                """,
                (
                    habit.id,
                    habit.name,
                    habit.emoji,
                    habit.color,
                    habit.frequency.type,
                    habit.frequency.times_per_week,
                    habit.created_at,
                    habit.archived,
                ),
            )
        return habit

    def delete_habit(self, habit_id: str) -> bool:
        with self.pool.connection() as conn:
            cur = conn.execute("DELETE FROM habits WHERE id = %s", (habit_id,))
            return cur.rowcount > 0

    # ---------- checks ----------

    def list_checks(
        self,
        habit_id: str | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Check]:
        conditions, params = [], []
        if habit_id is not None:
            conditions.append("habit_id = %s")
            params.append(habit_id)
        if start is not None:
            conditions.append("date >= %s")
            params.append(start)
        if end is not None:
            conditions.append("date <= %s")
            params.append(end)

        sql = "SELECT habit_id, date, done FROM checks"
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY date, habit_id"

        with self.pool.connection() as conn:
            return [Check(**r) for r in conn.execute(sql, params).fetchall()]

    def set_check(self, check: Check) -> Check:
        with self.pool.connection() as conn:
            conn.execute(
                """
                INSERT INTO checks (habit_id, date, done) VALUES (%s, %s, %s)
                ON CONFLICT (habit_id, date) DO UPDATE SET done = EXCLUDED.done
                """,
                (check.habit_id, check.date, check.done),
            )
        return check

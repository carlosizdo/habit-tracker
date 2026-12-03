"""Almacenamiento en Postgres (producción: Neon, plan gratuito).

- Usa un pool de conexiones (psycopg_pool) para no abrir una conexión nueva
  en cada petición.
- Al arrancar aplica las migraciones pendientes (migrate.py y la carpeta
  migrations/), que definen las tablas.
- La clave primaria (habit_id, date) garantiza un solo check por día, y
  ON CONFLICT ... DO UPDATE lo reemplaza (un "upsert").
"""

from datetime import UTC, date, datetime

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from ..models import Check, Frequency, Habit, User
from .base import EmailAlreadyRegistered, Store
from .migrate import migrate

HABIT_COLUMNS = (
    "id, name, emoji, color, frequency_type, times_per_week, created_at, archived, user_id"
)
USER_COLUMNS = "id, email, password_hash, is_demo, created_at, token_version"


def _row_to_habit(row: dict) -> Habit:
    return Habit(
        id=row["id"],
        name=row["name"],
        emoji=row["emoji"],
        color=row["color"],
        frequency=Frequency(type=row["frequency_type"], times_per_week=row["times_per_week"]),
        # Postgres devuelve TIMESTAMPTZ en la zona de la sesión: lo pasamos a UTC
        # para responder igual que JsonStore
        created_at=row["created_at"].astimezone(UTC),
        archived=row["archived"],
        user_id=row["user_id"],
    )


def _row_to_user(row: dict) -> User:
    return User(**{**row, "created_at": row["created_at"].astimezone(UTC)})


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
            migrate(conn)

    def close(self) -> None:
        self.pool.close()

    # ---------- usuarios ----------

    def create_user(self, user: User) -> User:
        user = user.model_copy(update={"email": user.email.lower()})
        try:
            with self.pool.connection() as conn:
                conn.execute(
                    f"INSERT INTO users ({USER_COLUMNS}) VALUES (%s, %s, %s, %s, %s, %s)",
                    (
                        user.id,
                        user.email,
                        user.password_hash,
                        user.is_demo,
                        user.created_at,
                        user.token_version,
                    ),
                )
        except psycopg.errors.UniqueViolation as e:
            raise EmailAlreadyRegistered(user.email) from e
        return user

    def get_user(self, user_id: str) -> User | None:
        with self.pool.connection() as conn:
            row = conn.execute(
                f"SELECT {USER_COLUMNS} FROM users WHERE id = %s", (user_id,)
            ).fetchone()
        return _row_to_user(row) if row else None

    def get_user_by_email(self, email: str) -> User | None:
        with self.pool.connection() as conn:
            row = conn.execute(
                f"SELECT {USER_COLUMNS} FROM users WHERE lower(email) = lower(%s)", (email,)
            ).fetchone()
        return _row_to_user(row) if row else None

    def delete_demo_users_created_before(self, moment: datetime) -> int:
        # ON DELETE CASCADE borra sus hábitos y, en cadena, sus checks
        with self.pool.connection() as conn:
            cur = conn.execute("DELETE FROM users WHERE is_demo AND created_at < %s", (moment,))
            return cur.rowcount

    def revoke_sessions(self, user_id: str, new_password_hash: str | None = None) -> int | None:
        # Una sola sentencia: el incremento es atómico aunque lleguen dos a la vez
        with self.pool.connection() as conn:
            row = conn.execute(
                "UPDATE users SET token_version = token_version + 1,"
                " password_hash = COALESCE(%s, password_hash)"
                " WHERE id = %s RETURNING token_version",
                (new_password_hash, user_id),
            ).fetchone()
        return row["token_version"] if row else None

    def delete_user(self, user_id: str) -> bool:
        # ON DELETE CASCADE borra sus hábitos y, en cadena, sus checks
        with self.pool.connection() as conn:
            return conn.execute("DELETE FROM users WHERE id = %s", (user_id,)).rowcount > 0

    def count_demo_users(self) -> int:
        with self.pool.connection() as conn:
            return conn.execute("SELECT count(*) AS n FROM users WHERE is_demo").fetchone()["n"]

    def claim_orphan_habits(self, user_id: str) -> int:
        with self.pool.connection() as conn:
            cur = conn.execute("UPDATE habits SET user_id = %s WHERE user_id IS NULL", (user_id,))
            return cur.rowcount

    # ---------- hábitos ----------

    def list_habits(self, user_id: str, include_archived: bool = False) -> list[Habit]:
        sql = f"SELECT {HABIT_COLUMNS} FROM habits WHERE user_id = %s"
        if not include_archived:
            sql += " AND NOT archived"
        sql += " ORDER BY created_at"
        with self.pool.connection() as conn:
            return [_row_to_habit(r) for r in conn.execute(sql, (user_id,)).fetchall()]

    def get_habit(self, user_id: str, habit_id: str) -> Habit | None:
        with self.pool.connection() as conn:
            row = conn.execute(
                f"SELECT {HABIT_COLUMNS} FROM habits WHERE id = %s AND user_id = %s",
                (habit_id, user_id),
            ).fetchone()
        return _row_to_habit(row) if row else None

    def save_habit(self, habit: Habit) -> Habit:
        with self.pool.connection() as conn:
            conn.execute(
                f"""
                INSERT INTO habits ({HABIT_COLUMNS})
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    name = EXCLUDED.name,
                    emoji = EXCLUDED.emoji,
                    color = EXCLUDED.color,
                    frequency_type = EXCLUDED.frequency_type,
                    times_per_week = EXCLUDED.times_per_week,
                    archived = EXCLUDED.archived
                -- Defensa extra: nunca sobrescribir un hábito de otro usuario
                WHERE habits.user_id = EXCLUDED.user_id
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
                    habit.user_id,
                ),
            )
        return habit

    def delete_habit(self, user_id: str, habit_id: str) -> bool:
        with self.pool.connection() as conn:
            cur = conn.execute(
                "DELETE FROM habits WHERE id = %s AND user_id = %s", (habit_id, user_id)
            )
            return cur.rowcount > 0

    # ---------- checks ----------

    def list_checks(
        self,
        user_id: str,
        habit_id: str | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Check]:
        # Los checks no tienen user_id: se filtran por el dueño de su hábito
        conditions, params = ["h.user_id = %s"], [user_id]
        if habit_id is not None:
            conditions.append("c.habit_id = %s")
            params.append(habit_id)
        if start is not None:
            conditions.append("c.date >= %s")
            params.append(start)
        if end is not None:
            conditions.append("c.date <= %s")
            params.append(end)

        sql = (
            "SELECT c.habit_id, c.date, c.done FROM checks c"
            " JOIN habits h ON h.id = c.habit_id"
            f" WHERE {' AND '.join(conditions)}"
            " ORDER BY c.date, c.habit_id"
        )
        with self.pool.connection() as conn:
            return [Check(**r) for r in conn.execute(sql, params).fetchall()]

    def import_data(self, habits: list[Habit], checks: list[Check]) -> None:
        # Una transacción (la del bloque `with`): o entra todo o nada
        with self.pool.connection() as conn, conn.cursor() as cur:
            cur.executemany(
                f"INSERT INTO habits ({HABIT_COLUMNS}) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                [
                    (
                        h.id,
                        h.name,
                        h.emoji,
                        h.color,
                        h.frequency.type,
                        h.frequency.times_per_week,
                        h.created_at,
                        h.archived,
                        h.user_id,
                    )
                    for h in habits
                ],
            )
            cur.executemany(
                "INSERT INTO checks (habit_id, date, done) VALUES (%s, %s, %s)",
                [(c.habit_id, c.date, c.done) for c in checks],
            )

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

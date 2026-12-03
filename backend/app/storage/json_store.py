"""Almacenamiento en ficheros JSON (desarrollo local y tests).

Datos:
- users.json: usuarios (email + hash de la contraseña).
- habits.json: hábitos, cada uno con su user_id.
- checks.json: checks (un registro por hábito y día). No llevan user_id: un
  check es del usuario dueño de su hábito.

Escritura atómica: se escribe en un fichero temporal en la misma carpeta y
luego se renombra con os.replace(). El renombrado es atómico, así que si el
proceso muere a mitad, el JSON anterior sigue intacto.

Lock: FastAPI ejecuta los endpoints síncronos en varios hilos, así que un
threading.Lock evita que dos peticiones lean y escriban a la vez.
"""

import json
import os
import tempfile
import threading
from datetime import date, datetime
from pathlib import Path

from ..models import Check, Habit, User
from .base import EmailAlreadyRegistered, Store


class JsonStore(Store):
    def __init__(self, data_dir: Path | str):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.users_file = self.data_dir / "users.json"
        self.habits_file = self.data_dir / "habits.json"
        self.checks_file = self.data_dir / "checks.json"
        self._lock = threading.Lock()

    # ---------- helpers de disco ----------

    def _read(self, path: Path) -> list[dict]:
        if not path.exists():
            return []
        with path.open(encoding="utf-8") as f:
            return json.load(f)

    def _write(self, path: Path, items: list[dict]) -> None:
        fd, tmp = tempfile.mkstemp(dir=self.data_dir, prefix=path.name, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(items, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def _load_users(self) -> list[User]:
        return [User.model_validate(u) for u in self._read(self.users_file)]

    def _save_users(self, users: list[User]) -> None:
        self._write(self.users_file, [u.model_dump(mode="json") for u in users])

    def _load_habits(self) -> list[Habit]:
        return [Habit.model_validate(h) for h in self._read(self.habits_file)]

    def _save_habits(self, habits: list[Habit]) -> None:
        self._write(self.habits_file, [h.model_dump(mode="json") for h in habits])

    def _load_checks(self) -> list[Check]:
        return [Check.model_validate(c) for c in self._read(self.checks_file)]

    def _save_checks(self, checks: list[Check]) -> None:
        self._write(self.checks_file, [c.model_dump(mode="json") for c in checks])

    def _delete_habits_where(self, condition) -> int:
        """Borra los hábitos que cumplan `condition` y sus checks.

        No toma el lock: lo pone quien la llama.
        """
        habits = self._load_habits()
        gone = {h.id for h in habits if condition(h)}
        if gone:
            self._save_habits([h for h in habits if h.id not in gone])
            self._save_checks([c for c in self._load_checks() if c.habit_id not in gone])
        return len(gone)

    # ---------- usuarios ----------

    def create_user(self, user: User) -> User:
        with self._lock:
            users = self._load_users()
            if any(u.email == user.email.lower() for u in users):
                raise EmailAlreadyRegistered(user.email)
            user = user.model_copy(update={"email": user.email.lower()})
            self._save_users([*users, user])
        return user

    def get_user(self, user_id: str) -> User | None:
        with self._lock:
            return next((u for u in self._load_users() if u.id == user_id), None)

    def get_user_by_email(self, email: str) -> User | None:
        with self._lock:
            return next((u for u in self._load_users() if u.email == email.lower()), None)

    def delete_demo_users_created_before(self, moment: datetime) -> int:
        with self._lock:
            users = self._load_users()
            expired = {u.id for u in users if u.is_demo and u.created_at < moment}
            if expired:
                self._delete_habits_where(lambda h: h.user_id in expired)
                self._save_users([u for u in users if u.id not in expired])
        return len(expired)

    def revoke_sessions(self, user_id: str, new_password_hash: str | None = None) -> int | None:
        with self._lock:
            users = self._load_users()
            user = next((u for u in users if u.id == user_id), None)
            if user is None:
                return None
            user.token_version += 1
            if new_password_hash is not None:
                user.password_hash = new_password_hash
            self._save_users(users)
            return user.token_version

    def delete_user(self, user_id: str) -> bool:
        with self._lock:
            users = self._load_users()
            if not any(u.id == user_id for u in users):
                return False
            self._delete_habits_where(lambda h: h.user_id == user_id)
            self._save_users([u for u in users if u.id != user_id])
        return True

    def count_demo_users(self) -> int:
        with self._lock:
            return sum(1 for u in self._load_users() if u.is_demo)

    def claim_orphan_habits(self, user_id: str) -> int:
        with self._lock:
            habits = self._load_habits()
            orphans = [h for h in habits if h.user_id is None]
            if orphans:
                self._save_habits(
                    [
                        h.model_copy(update={"user_id": user_id}) if h.user_id is None else h
                        for h in habits
                    ]
                )
        return len(orphans)

    # ---------- hábitos ----------

    def list_habits(self, user_id: str, include_archived: bool = False) -> list[Habit]:
        with self._lock:
            habits = [h for h in self._load_habits() if h.user_id == user_id]
        return habits if include_archived else [h for h in habits if not h.archived]

    def get_habit(self, user_id: str, habit_id: str) -> Habit | None:
        with self._lock:
            return next(
                (h for h in self._load_habits() if h.id == habit_id and h.user_id == user_id),
                None,
            )

    def save_habit(self, habit: Habit) -> Habit:
        with self._lock:
            habits = [h for h in self._load_habits() if h.id != habit.id]
            habits.append(habit)
            habits.sort(key=lambda h: h.created_at)
            self._save_habits(habits)
        return habit

    def delete_habit(self, user_id: str, habit_id: str) -> bool:
        with self._lock:
            return (
                self._delete_habits_where(lambda h: h.id == habit_id and h.user_id == user_id) > 0
            )

    def import_data(self, habits: list[Habit], checks: list[Check]) -> None:
        with self._lock:
            all_habits = sorted([*self._load_habits(), *habits], key=lambda h: h.created_at)
            all_checks = sorted([*self._load_checks(), *checks], key=lambda c: (c.date, c.habit_id))
            # Los checks primero: si falla el segundo fichero, quedan checks de
            # hábitos que no existen, que nadie ve (se filtran por hábito)
            self._save_checks(all_checks)
            self._save_habits(all_habits)

    # ---------- checks ----------

    def list_checks(
        self,
        user_id: str,
        habit_id: str | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Check]:
        with self._lock:
            mine = {h.id for h in self._load_habits() if h.user_id == user_id}
            checks = self._load_checks()
        return [
            c
            for c in checks
            if c.habit_id in mine
            and (habit_id is None or c.habit_id == habit_id)
            and (start is None or c.date >= start)
            and (end is None or c.date <= end)
        ]

    def set_check(self, check: Check) -> Check:
        with self._lock:
            checks = [
                c
                for c in self._load_checks()
                if not (c.habit_id == check.habit_id and c.date == check.date)
            ]
            checks.append(check)
            checks.sort(key=lambda c: (c.date, c.habit_id))
            self._save_checks(checks)
        return check

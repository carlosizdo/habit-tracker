"""Almacenamiento en ficheros JSON.

Todo el acceso a disco pasa por esta clase, así que si más adelante quieres
cambiar a SQLite o Postgres solo hay que reescribir este fichero.

Datos:
- habits.json: lista de hábitos.
- checks.json: lista de checks (un registro por hábito y día).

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
from datetime import date
from pathlib import Path

from ..models import Check, Habit
from .base import Store


class JsonStore(Store):
    def __init__(self, data_dir: Path | str):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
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

    def _load_habits(self) -> list[Habit]:
        return [Habit.model_validate(h) for h in self._read(self.habits_file)]

    def _save_habits(self, habits: list[Habit]) -> None:
        self._write(self.habits_file, [h.model_dump(mode="json") for h in habits])

    def _load_checks(self) -> list[Check]:
        return [Check.model_validate(c) for c in self._read(self.checks_file)]

    def _save_checks(self, checks: list[Check]) -> None:
        self._write(self.checks_file, [c.model_dump(mode="json") for c in checks])

    # ---------- hábitos ----------

    def list_habits(self, include_archived: bool = False) -> list[Habit]:
        with self._lock:
            habits = self._load_habits()
        return habits if include_archived else [h for h in habits if not h.archived]

    def get_habit(self, habit_id: str) -> Habit | None:
        with self._lock:
            return next((h for h in self._load_habits() if h.id == habit_id), None)

    def save_habit(self, habit: Habit) -> Habit:
        """Crea el hábito o lo reemplaza si ya existe uno con ese id."""
        with self._lock:
            habits = [h for h in self._load_habits() if h.id != habit.id]
            habits.append(habit)
            habits.sort(key=lambda h: h.created_at)
            self._save_habits(habits)
        return habit

    def delete_habit(self, habit_id: str) -> bool:
        """Borra el hábito y todos sus checks. Devuelve False si no existía."""
        with self._lock:
            habits = self._load_habits()
            remaining = [h for h in habits if h.id != habit_id]
            if len(remaining) == len(habits):
                return False
            self._save_habits(remaining)
            self._save_checks([c for c in self._load_checks() if c.habit_id != habit_id])
        return True

    # ---------- checks ----------

    def list_checks(
        self,
        habit_id: str | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Check]:
        """Checks filtrados por hábito y/o rango de fechas (ambos extremos incluidos)."""
        with self._lock:
            checks = self._load_checks()
        return [
            c
            for c in checks
            if (habit_id is None or c.habit_id == habit_id)
            and (start is None or c.date >= start)
            and (end is None or c.date <= end)
        ]

    def set_check(self, check: Check) -> Check:
        """Marca o desmarca un día. Si ya había un check ese día, lo reemplaza."""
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

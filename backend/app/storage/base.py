"""Interfaz común de almacenamiento.

La API solo conoce esta clase. Hay dos implementaciones:

- JsonStore: ficheros JSON. Para desarrollo local y tests, sin instalar nada.
- PostgresStore: base de datos Postgres. Para producción (Neon), porque el
  disco del plan gratuito de Render se borra en cada reinicio.

create_app() elige una u otra según exista o no DATABASE_URL.
"""

from abc import ABC, abstractmethod
from datetime import date

from ..models import Check, Habit


class Store(ABC):
    # ---------- hábitos ----------

    @abstractmethod
    def list_habits(self, include_archived: bool = False) -> list[Habit]: ...

    @abstractmethod
    def get_habit(self, habit_id: str) -> Habit | None: ...

    @abstractmethod
    def save_habit(self, habit: Habit) -> Habit:
        """Crea el hábito o lo reemplaza si ya existe uno con ese id."""

    @abstractmethod
    def delete_habit(self, habit_id: str) -> bool:
        """Borra el hábito y sus checks. Devuelve False si no existía."""

    # ---------- checks ----------

    @abstractmethod
    def list_checks(
        self,
        habit_id: str | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Check]:
        """Checks filtrados por hábito y/o rango de fechas (extremos incluidos)."""

    @abstractmethod
    def set_check(self, check: Check) -> Check:
        """Marca o desmarca un día. Si ya había un check ese día, lo reemplaza."""

    # ---------- ciclo de vida ----------

    def close(self) -> None:  # noqa: B027 (vacío a propósito: JsonStore no necesita cerrar nada)
        """Libera recursos (conexiones). Por defecto no hace nada."""

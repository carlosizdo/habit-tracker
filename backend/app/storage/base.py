"""Interfaz común de almacenamiento.

La API solo conoce esta clase. Hay dos implementaciones:

- JsonStore: ficheros JSON. Para desarrollo local y tests, sin instalar nada.
- PostgresStore: base de datos Postgres. Para producción (Neon), porque el
  disco del plan gratuito de Render se borra en cada reinicio.

create_app() elige una u otra según exista o no DATABASE_URL.

Todo lo que toca hábitos o checks recibe el `user_id` del usuario que hace la
petición y solo ve lo suyo: el aislamiento entre usuarios vive aquí, no en los
routers, para que sea imposible olvidarlo en un endpoint nuevo.
"""

from abc import ABC, abstractmethod
from datetime import date, datetime

from ..models import Check, Habit, User


class EmailAlreadyRegistered(Exception):
    pass


class Store(ABC):
    # ---------- usuarios ----------

    @abstractmethod
    def create_user(self, user: User) -> User:
        """Lanza EmailAlreadyRegistered si el email ya existe."""

    @abstractmethod
    def get_user(self, user_id: str) -> User | None: ...

    @abstractmethod
    def get_user_by_email(self, email: str) -> User | None: ...

    @abstractmethod
    def delete_demo_users_created_before(self, moment: datetime) -> int:
        """Borra los usuarios demo antiguos (y sus datos). Devuelve cuántos."""

    @abstractmethod
    def revoke_sessions(self, user_id: str, new_password_hash: str | None = None) -> int | None:
        """Incrementa token_version (invalida todos los tokens del usuario) y,
        si se indica, cambia la contraseña a la vez. Devuelve la versión nueva
        o None si el usuario no existe."""

    @abstractmethod
    def delete_user(self, user_id: str) -> bool:
        """Borra el usuario, sus hábitos y sus checks. False si no existía."""

    @abstractmethod
    def count_demo_users(self) -> int:
        """Usuarios demo que existen ahora (para el límite global de demos)."""

    @abstractmethod
    def claim_orphan_habits(self, user_id: str) -> int:
        """Asigna a este usuario los hábitos sin dueño (anteriores a los usuarios)."""

    # ---------- hábitos ----------

    @abstractmethod
    def list_habits(self, user_id: str, include_archived: bool = False) -> list[Habit]: ...

    @abstractmethod
    def get_habit(self, user_id: str, habit_id: str) -> Habit | None:
        """None si no existe o si es de otro usuario."""

    @abstractmethod
    def save_habit(self, habit: Habit) -> Habit:
        """Crea el hábito o lo reemplaza si ya existe uno con ese id.

        habit.user_id debe venir rellenado; los routers comprueban antes con
        get_habit() que el hábito existente es del mismo usuario.
        """

    @abstractmethod
    def delete_habit(self, user_id: str, habit_id: str) -> bool:
        """Borra el hábito y sus checks. False si no existe o es de otro usuario."""

    @abstractmethod
    def import_data(self, habits: list[Habit], checks: list[Check]) -> None:
        """Añade hábitos nuevos (ya con id nuevo y user_id) y sus checks, todo o
        nada: si algo falla no queda nada a medias."""

    # ---------- checks ----------

    @abstractmethod
    def list_checks(
        self,
        user_id: str,
        habit_id: str | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> list[Check]:
        """Checks de los hábitos del usuario, filtrados por hábito y/o fechas."""

    @abstractmethod
    def set_check(self, check: Check) -> Check:
        """Marca o desmarca un día (el router ya comprobó que el hábito es del usuario)."""

    # ---------- ciclo de vida ----------

    def close(self) -> None:  # noqa: B027 (vacío a propósito: JsonStore no necesita cerrar nada)
        """Libera recursos (conexiones). Por defecto no hace nada."""

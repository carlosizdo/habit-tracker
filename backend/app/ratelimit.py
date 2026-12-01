"""Límite de peticiones por IP con ventana deslizante (en memoria).

Se usan dos limitadores:
- Uno general para las rutas protegidas (p. ej. 60 peticiones/minuto).
- Otro, más estricto, para los intentos con token incorrecto (p. ej. 10/minuto),
  que frena a quien intente adivinar el token por fuerza bruta.

Al estar en memoria, cada proceso lleva su propia cuenta. Basta para una sola
instancia (el plan gratuito de Render); con varias habría que usar Redis.
"""

import threading
import time
from collections import deque
from collections.abc import Callable


class SlidingWindowLimiter:
    def __init__(
        self,
        limit: int,
        window_seconds: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.limit = limit
        self.window = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        hits = self._hits.setdefault(key, deque())
        while hits and now - hits[0] >= self.window:
            hits.popleft()
        return hits

    def is_full(self, key: str) -> bool:
        """¿Ya se alcanzó el límite? No cuenta como petición."""
        with self._lock:
            now = self._clock()
            full = len(self._prune(key, now)) >= self.limit
            if not self._hits[key]:
                del self._hits[key]  # no acumular claves vacías
            return full

    def hit(self, key: str) -> bool:
        """Registra una petición. Devuelve False si supera el límite (y no la cuenta)."""
        with self._lock:
            now = self._clock()
            hits = self._prune(key, now)
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            return True

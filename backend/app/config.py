"""Configuración leída de variables de entorno.

- API_TOKEN (obligatoria): token secreto que el frontend envía en cada
  petición como `Authorization: Bearer <token>`.
- DATABASE_URL: conexión a Postgres (producción, Neon). Si no está, se usan
  ficheros JSON en DATA_DIR.
- DATA_DIR: carpeta de los JSON (por defecto `data`).
- CORS_ORIGINS: orígenes permitidos separados por comas (la URL de Netlify).
- RATE_LIMIT_PER_MINUTE: peticiones por minuto e IP en las rutas protegidas (60).
- AUTH_FAILURES_PER_MINUTE: intentos con token incorrecto por minuto e IP (10).
- APP_TIMEZONE: zona horaria para saber qué día es "hoy" (por defecto
  Europe/Madrid; el servidor de Render funciona en UTC).
"""

import os
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

DEFAULT_CORS = "http://localhost:5500,http://127.0.0.1:5500"


def normalize_origin(origin: str) -> str:
    """El navegador envía el origen como `https://dominio` (sin barra final).

    Aceptamos también `dominio` a secas o con `/` al final, que es fácil
    escribir así en el panel de Render.
    """
    origin = origin.strip().rstrip("/")
    if "://" not in origin:
        origin = f"https://{origin}"
    return origin


@dataclass(frozen=True)
class Settings:
    api_token: str
    data_dir: Path = Path("data")
    cors_origins: list[str] = field(default_factory=lambda: DEFAULT_CORS.split(","))
    timezone: str = "Europe/Madrid"
    database_url: str | None = None
    rate_limit_per_minute: int = 60
    auth_failures_per_minute: int = 10

    @classmethod
    def from_env(cls) -> "Settings":
        token = os.environ.get("API_TOKEN", "").strip()
        if not token:
            raise RuntimeError(
                "Falta la variable de entorno API_TOKEN. "
                "En local: export API_TOKEN=un-token-cualquiera"
            )
        origins = os.environ.get("CORS_ORIGINS", DEFAULT_CORS)
        return cls(
            api_token=token,
            data_dir=Path(os.environ.get("DATA_DIR", "data")),
            cors_origins=[normalize_origin(o) for o in origins.split(",") if o.strip()],
            timezone=os.environ.get("APP_TIMEZONE", "Europe/Madrid"),
            database_url=os.environ.get("DATABASE_URL", "").strip() or None,
            rate_limit_per_minute=int(os.environ.get("RATE_LIMIT_PER_MINUTE", "60")),
            auth_failures_per_minute=int(os.environ.get("AUTH_FAILURES_PER_MINUTE", "10")),
        )

    def today(self) -> date:
        return datetime.now(ZoneInfo(self.timezone)).date()

"""Configuración leída de variables de entorno.

- JWT_SECRET (obligatoria): clave con la que se firman los tokens de acceso
  (JWT). Larga y aleatoria; si cambia, todas las sesiones dejan de valer.
- JWT_EXPIRE_DAYS: días que dura una sesión antes de volver a iniciar sesión (30).
- DATABASE_URL: conexión a Postgres (producción, Neon). Si no está, se usan
  ficheros JSON en DATA_DIR.
- DATA_DIR: carpeta de los JSON (por defecto `data`).
- CORS_ORIGINS: orígenes permitidos separados por comas (la URL de Netlify).
- RATE_LIMIT_PER_MINUTE: peticiones por minuto e IP en las rutas protegidas (60).
- AUTH_FAILURES_PER_MINUTE: logins o tokens fallidos por minuto e IP (10).
- SIGNUPS_PER_MINUTE: registros y demos nuevas por minuto e IP (5).
- MAX_ACTIVE_DEMOS: usuarios demo que pueden existir a la vez (500). Al
  llegar, /auth/demo responde 503 hasta que caduquen los más antiguos.
- CLIENT_IP_HEADER: cabecera con la IP real del cliente que pone un proxy de
  confianza. En Render: cf-connecting-ip (Cloudflare la sobrescribe siempre y
  rechaza la petición si la manda el cliente). Sin ella, la IP de la conexión.
- APP_TIMEZONE: zona horaria para saber qué día es "hoy" (por defecto
  Europe/Madrid; el servidor de Render funciona en UTC).
"""

import os
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

DEFAULT_CORS = "http://localhost:5500,http://127.0.0.1:5500"

# Orígenes de la app nativa (Capacitor sirve la web desde el propio móvil).
# Se permiten siempre, además de CORS_ORIGINS. No abre nada a otras webs: la
# API no usa cookies (el token va en la cabecera Authorization), así que una
# página en https://localhost no puede actuar con la sesión de nadie.
NATIVE_APP_ORIGINS = ("capacitor://localhost", "https://localhost")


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
    jwt_secret: str
    data_dir: Path = Path("data")
    cors_origins: list[str] = field(default_factory=lambda: DEFAULT_CORS.split(","))
    timezone: str = "Europe/Madrid"
    database_url: str | None = None
    rate_limit_per_minute: int = 60
    auth_failures_per_minute: int = 10
    signups_per_minute: int = 5
    jwt_expire_days: int = 30
    demo_hours: int = 24  # los usuarios demo se borran pasado este tiempo
    client_ip_header: str | None = None
    max_active_demos: int = 500

    @classmethod
    def from_env(cls) -> "Settings":
        secret = os.environ.get("JWT_SECRET", "").strip()
        if not secret:
            raise RuntimeError(
                "Falta la variable de entorno JWT_SECRET. "
                "En local: export JWT_SECRET=un-secreto-cualquiera"
            )
        origins = os.environ.get("CORS_ORIGINS", DEFAULT_CORS)
        return cls(
            jwt_secret=secret,
            data_dir=Path(os.environ.get("DATA_DIR", "data")),
            cors_origins=[normalize_origin(o) for o in origins.split(",") if o.strip()],
            timezone=os.environ.get("APP_TIMEZONE", "Europe/Madrid"),
            database_url=os.environ.get("DATABASE_URL", "").strip() or None,
            rate_limit_per_minute=int(os.environ.get("RATE_LIMIT_PER_MINUTE", "60")),
            auth_failures_per_minute=int(os.environ.get("AUTH_FAILURES_PER_MINUTE", "10")),
            signups_per_minute=int(os.environ.get("SIGNUPS_PER_MINUTE", "5")),
            jwt_expire_days=int(os.environ.get("JWT_EXPIRE_DAYS", "30")),
            max_active_demos=int(os.environ.get("MAX_ACTIVE_DEMOS", "500")),
            client_ip_header=os.environ.get("CLIENT_IP_HEADER", "").strip().lower() or None,
        )

    def today(self) -> date:
        return datetime.now(ZoneInfo(self.timezone)).date()

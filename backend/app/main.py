"""Punto de entrada de la API.

Se usa una *factory* (create_app) en vez de un `app` global para que los
tests puedan crear una app con su propia configuración y carpeta de datos.

Arrancar en local:
    uvicorn app.main:create_app --factory --reload
"""

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings
from .deps import require_token
from .routers import checks, habits
from .storage import JsonStore


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    app = FastAPI(title="Habit Tracker API", version="0.1.0")
    app.state.settings = settings
    app.state.store = JsonStore(settings.data_dir)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.get("/health", tags=["meta"])
    def health():
        """Sin token: lo usa Fly.io para saber si la app está viva."""
        return {"status": "ok"}

    protected = [Depends(require_token)]
    app.include_router(habits.router, dependencies=protected)
    app.include_router(checks.router, dependencies=protected)

    return app

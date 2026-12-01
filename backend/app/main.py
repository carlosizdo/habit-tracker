"""Punto de entrada de la API.

Se usa una *factory* (create_app) en vez de un `app` global para que los
tests puedan crear una app con su propia configuración y almacenamiento.

Arrancar en local:
    uvicorn app.main:create_app --factory --reload
"""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings
from .deps import require_token
from .ratelimit import SlidingWindowLimiter
from .routers import checks, habits
from .storage import Store, make_store


def create_app(settings: Settings | None = None, store: Store | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    store = store or make_store(settings.database_url, settings.data_dir)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        store.close()  # cierra el pool de conexiones al parar el servidor

    app = FastAPI(title="Habit Tracker API", version="0.2.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.store = store
    app.state.rate_limiter = SlidingWindowLimiter(settings.rate_limit_per_minute)
    app.state.auth_limiter = SlidingWindowLimiter(settings.auth_failures_per_minute)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.api_route("/health", methods=["GET", "HEAD"], tags=["meta"])
    def health():
        """Sin token: lo usa Render para saber si la app está viva."""
        return {"status": "ok"}

    protected = [Depends(require_token)]
    app.include_router(habits.router, dependencies=protected)
    app.include_router(checks.router, dependencies=protected)

    return app

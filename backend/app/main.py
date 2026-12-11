"""FastAPI application entrypoint."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import inspect

from app.api.router import api_router
from app.core.config import get_settings
from app.core.database import SessionLocal, engine
from app.core.logging_config import setup_logging
from app.services.seed import seed_initial_data

logger = logging.getLogger("utbk.app")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize local storage directory and seed default UTBK categories on startup."""
    settings = get_settings()
    settings.storage_path.mkdir(parents=True, exist_ok=True)

    inspector = inspect(engine)
    if inspector.has_table("categories"):
        with SessionLocal() as db:
            seed_initial_data(db)
    logger.info("Application started (env=%s)", settings.app_env)
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    setup_logging(settings.storage_path)

    app = FastAPI(
        title=settings.app_name,
        version="0.7.0",
        description="Private UTBK/SNBT Mathematics Question Bank, LaTeX Digitization & AI Generator",
        lifespan=lifespan,
    )

    raw_origins = [settings.frontend_origin, "http://127.0.0.1:3000"]
    if settings.cors_allowed_origins.strip():
        raw_origins.extend(settings.cors_allowed_origins.split(","))
    allowed_origins: list[str] = []
    for origin in raw_origins:
        cleaned = origin.strip().rstrip("/")
        if cleaned and cleaned not in allowed_origins:
            allowed_origins.append(cleaned)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def _log_unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Terjadi kesalahan internal. Detail tercatat di log sistem (Settings > System Health)."},
        )

    app.include_router(api_router)
    return app


app = create_app()

"""FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import get_settings
from app.core.logging import get_logger, setup_logging
from app.core.paths import STATIC_DIR, ensure_data_dirs
from app.db.session import init_db
from app.services.tasks.manager import get_task_manager
from app.web.deps import RequireLogin
from app.web.routes import (
    auth,
    categories,
    dashboard,
    exports,
    logs,
    sources,
    tasks,
)
from app.web.routes import (
    settings as settings_routes,
)

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    ensure_data_dirs()
    await init_db()
    manager = get_task_manager()
    await manager.start()
    logger.info("Application started (env=%s)", get_settings().app_env)
    try:
        yield
    finally:
        await manager.stop()
        logger.info("Application stopped")


def create_app() -> FastAPI:
    app = FastAPI(title="Telegram Contact Parser", lifespan=lifespan)

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    app.include_router(auth.router)
    app.include_router(dashboard.router)
    app.include_router(tasks.router)
    app.include_router(sources.router)
    app.include_router(categories.router)
    app.include_router(settings_routes.router)
    app.include_router(exports.router)
    app.include_router(logs.router)

    @app.exception_handler(RequireLogin)
    async def _require_login_handler(request: Request, exc: RequireLogin):
        return RedirectResponse(url="/login", status_code=303)

    @app.get("/healthz")
    async def healthz():
        return {"status": "ok"}

    return app


app = create_app()

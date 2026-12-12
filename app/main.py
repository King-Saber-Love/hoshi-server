"""hoshi-server FastAPI entrypoint."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from contextlib import asynccontextmanager

from fastapi import FastAPI

from .config import AppConfig, load_config
from .db import Database
from .routes import admin, user
from .web.routes import router as admin_ui_router


@dataclass
class AppState:
    cfg: AppConfig
    db: Database


def create_app(config_path: Path | None = None, database_path: Path | None = None) -> FastAPI:
    cfg = load_config(config_path)
    db_path = database_path or cfg.server.database
    db = Database(db_path)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        try:
            yield
        finally:
            db.close()

    app = FastAPI(title="hoshi-server", version="0.1.0", lifespan=lifespan)
    app.state.cfg = cfg
    app.state.db = db
    app.include_router(user.router)
    app.include_router(admin.router)
    app.include_router(admin_ui_router)

    @app.get("/healthz")
    def healthz():
        return {"ok": True}

    return app


# Default ASGI app for uvicorn app.main:app
try:
    app = create_app()
except FileNotFoundError:
    # Allow importing the module without a local hoshi.yml (tests create their own app).
    app = FastAPI(title="hoshi-server-unconfigured")

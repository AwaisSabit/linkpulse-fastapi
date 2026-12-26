"""LinkPulse application factory and entry point.

Run locally with:
    uvicorn app.main:app --reload --port 8000

Checks are on demand: call POST /monitors/{id}/check for one monitor or
POST /monitors/check-all for every enabled monitor, for example from
cron. There is no built-in background scheduler.
"""

from __future__ import annotations

import httpx
from fastapi import FastAPI

from app import __version__
from app.config import Settings
from app.database import Base, make_engine, make_session_factory
from app.routers import checks, incidents, monitors, summary


def create_app(
    settings: Settings | None = None,
    transport: httpx.BaseTransport | None = None,
) -> FastAPI:
    """Build an app instance.

    ``transport`` lets tests inject httpx.MockTransport so checks never
    touch the real network. Production passes None for real requests.
    """
    settings = settings or Settings.from_env()
    engine = make_engine(settings.database_url)
    # Import models so their tables are registered before create_all.
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)

    app = FastAPI(
        title="LinkPulse",
        version=__version__,
        description=(
            "Uptime monitor API: manage HTTP monitors, run checks on "
            "demand, and read history, incidents, and uptime statistics."
        ),
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    app.state.http_transport = transport

    @app.get("/health", tags=["system"])
    def health() -> dict:
        return {"status": "ok", "service": "linkpulse", "version": __version__}

    @app.get("/", tags=["system"])
    def root() -> dict:
        return {
            "service": "linkpulse",
            "version": __version__,
            "docs": "/docs",
            "health": "/health",
            "status": "/status",
        }

    # Checks first so POST /monitors/check-all is not read as a monitor id.
    app.include_router(checks.router)
    app.include_router(monitors.router)
    app.include_router(summary.router)
    app.include_router(incidents.router)
    return app


app = create_app()

"""The Separ API: REST under ``/v1`` and MCP under ``/mcp/``."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from separ_api import __version__, open_work
from separ_api.api import cases, console, help, letters, me, reminders
from separ_api.core_auth import issuer
from separ_api.core_client import get_core_client
from separ_api.db import Db, engine, sessions
from separ_api.errors import Problem, install_problem_handlers
from separ_api.http_guard import Guard
from separ_api.mcp_server import mcp_app, mcp_server
from separ_api.services import rate
from separ_api.settings import get_settings

log = logging.getLogger(__name__)
health = APIRouter(tags=["health"])


@health.get("/livez")
async def livez() -> dict[str, str]:
    return {"status": "ok"}


@health.get("/readyz")
async def readyz(db: Db) -> dict[str, str]:
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        log.warning("not ready: %s", type(exc).__name__)
        raise Problem(503, "unavailable", "The database cannot be reached") from exc
    return {"status": "ok"}


@health.get("/metrics", include_in_schema=False)
async def metrics() -> Response:
    """For Prometheus, inside the cluster only: the gateway does not route it."""
    try:
        async with sessions()() as session:
            waiting = await open_work.measure(session)
    except (OSError, SQLAlchemyError):
        waiting = ""  # an alert fires when these are missing
    return Response(generate_latest() + waiting.encode(), media_type=CONTENT_TYPE_LATEST)


@health.get("/.well-known/oauth-protected-resource/mcp", include_in_schema=False)
async def protected_resource() -> dict[str, object]:
    """RFC 9728: where an MCP client signs in."""
    base = get_settings().SEPAR_API_URL.rstrip("/")
    return {"resource": f"{base}/mcp/", "authorization_servers": [issuer()], "bearer_methods_supported": ["header"]}


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with mcp_server.session_manager.run():
        yield
    await get_core_client().aclose()
    await engine().dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Separ API",
        version=__version__,
        description="Contract review, labour-law rights and lawyers. Legal information, not legal representation.",
        lifespan=_lifespan,
        root_path=settings.ROOT_PATH,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Resana-Org"],
    )
    app.add_middleware(Guard)
    install_problem_handlers(app)
    app.include_router(health)
    for router in (me.router, cases.router, help.router, letters.router, reminders.router, console.router):
        app.include_router(router, prefix="/v1", dependencies=[Depends(rate.paced)])
    app.mount("/mcp", mcp_app(app))
    return app


def __getattr__(name: str) -> FastAPI:
    # `uvicorn separ_api.main:app` builds the app; importing this module does not
    if name == "app":
        return create_app()
    raise AttributeError(name)

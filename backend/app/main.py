"""FastAPI application entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request

from app.api import calculated, hierarchy, raw, settings_route
from app.config import get_runtime_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _cors_allow_origins() -> list[str]:
    """CORS_ORIGIN may be comma-separated (e.g. VM UI + localhost). Dev ports merged in."""
    rt = get_runtime_settings()
    from_env = [o.strip() for o in rt.cors_origin.split(",") if o.strip()]
    extras = [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8080",
        "http://localhost:8080",
        "http://127.0.0.1:8081",
        "http://localhost:8081",
    ]
    seen: set[str] = set()
    out: list[str] = []
    for o in from_env + extras:
        if o not in seen:
            seen.add(o)
            out.append(o)
    return out


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        logger.info(
            "SpectralViz API: hierarchy/calculated/raw use Fabric via config.local.json (no in-memory mock)."
        )
        yield

    app = FastAPI(title="SpectralViz Lakehouse API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_allow_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    @app.middleware("http")
    async def no_store_api_responses(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
            response.headers["Pragma"] = "no-cache"
        return response

    prefix = "/api/v1"
    app.include_router(hierarchy.router, prefix=prefix)
    app.include_router(calculated.router, prefix=prefix)
    app.include_router(raw.router, prefix=prefix)
    app.include_router(settings_route.router, prefix=prefix)

    @app.get(f"{prefix}/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()

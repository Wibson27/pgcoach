"""FastAPI application entry point."""

from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from pgcoach.api.routes import events, health, queries, recommendations, scans
from pgcoach.core.config import get_settings
from pgcoach.core.db import dispose_engines
from pgcoach.core.logging import configure_logging, get_logger

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    settings = get_settings()
    log.info("api_starting", model=settings.llm_model, agent_enabled=settings.agent_enabled)
    yield
    await dispose_engines()
    log.info("api_stopped")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="pgcoach",
        version="0.1.0",
        description="Postgres query-health advisor (LangGraph + hypopg).",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(queries.router)
    app.include_router(recommendations.router)
    app.include_router(events.router)
    app.include_router(scans.router)
    return app


app = create_app()


def run() -> None:
    uvicorn.run("pgcoach.api.main:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    run()

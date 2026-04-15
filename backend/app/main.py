"""
GenAI Platform — FastAPI application entry point.
"""

import asyncio
import sys
from contextlib import asynccontextmanager
import structlog
from fastapi import FastAPI

# ── Windows event loop fix ────────────────────────────────────────────────────
# Python 3.8+ on Windows defaults to ProactorEventLoop. Some async libraries
# (including older versions of aiosqlite) are incompatible with it.
# SelectorEventLoop is the safe choice for SQLite workloads on Windows.
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import make_asgi_app

from app.core.config import settings
from app.core.database import create_tables
from app.api.routers import (
    auth, use_cases, workflows, executions, monitoring, prompts, connectors
)

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("startup", app=settings.APP_NAME, version=settings.VERSION)
    await create_tables()
    yield
    logger.info("shutdown")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    description=(
        "GenAI Platform API — manage use cases, build configurable RAG/Agentic workflows, "
        "monitor token consumption and costs."
    ),
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Prometheus metrics ────────────────────────────────────────────────────────
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)

# ── Routers ───────────────────────────────────────────────────────────────────
API_PREFIX = "/api/v1"
app.include_router(auth.router,        prefix=API_PREFIX)
app.include_router(use_cases.router,   prefix=API_PREFIX)
app.include_router(workflows.router,   prefix=API_PREFIX)
app.include_router(executions.router,  prefix=API_PREFIX)
app.include_router(monitoring.router,  prefix=API_PREFIX)
app.include_router(prompts.router,     prefix=API_PREFIX)
app.include_router(connectors.router,  prefix=API_PREFIX)


@app.get("/health")
async def health():
    return {"status": "ok", "version": settings.VERSION}


@app.get("/")
async def root():
    return {
        "app": settings.APP_NAME,
        "version": settings.VERSION,
        "docs": "/docs",
        "redoc": "/redoc",
    }

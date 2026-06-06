"""
backend/main.py
─────────────────────────────────────────────────────────────────
FastAPI application factory.

Run locally:
  uvicorn backend.main:app --reload --port 8000

Production (Docker):
  uvicorn backend.main:app --host 0.0.0.0 --port 8000 --workers 2
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.routers import admin, documents, eval, query
from backend.core.config import settings
from backend.core.logging import configure_logging, get_logger
from backend.middleware.logging import RequestLoggingMiddleware

configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle."""
    logger.info(
        "app_startup",
        model=settings.chat_model,
        env="production" if settings.is_production else "development",
        chroma_dir=settings.chroma_persist_dir,
    )
    yield
    logger.info("app_shutdown")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Document Q&A API",
        description=(
            "Upload any PDF → automatic chunking + embedding → "
            "vector search → RAG-augmented streaming answers with citations."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # ── Middleware ────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestLoggingMiddleware)

    # ── Routers ───────────────────────────────────────────────
    app.include_router(documents.router)
    app.include_router(query.router)
    app.include_router(eval.router)
    app.include_router(admin.router)

    @app.get("/", tags=["root"])
    async def root():
        return {
            "name":    "Document Q&A API",
            "version": "1.0.0",
            "docs":    "/docs",
            "health":  "/admin/health",
        }

    @app.exception_handler(Exception)
    async def global_exception_handler(request, exc):
        logger.error("unhandled_exception", error=str(exc), path=str(request.url))
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "request_id": getattr(request.state, "request_id", "?")},
        )

    return app


app = create_app()

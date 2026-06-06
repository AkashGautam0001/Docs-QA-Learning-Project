"""
backend/core/logging.py
─────────────────────────────────────────────────────────────────
Structured logging with structlog.

In development  → pretty console output (colours, readable)
In production   → JSON lines (ship to Datadog, CloudWatch, Loki)

Usage anywhere in the codebase:
    from backend.core.logging import get_logger
    logger = get_logger(__name__)
    logger.info("document_uploaded", doc_id="abc", pages=12, size_kb=340)
"""
from __future__ import annotations

import logging
import sys

import structlog

from backend.core.config import settings


def configure_logging() -> None:
    """Call once at application startup."""
    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    if settings.is_production:
        # JSON lines — machine-parseable, ship to log aggregator
        renderer = structlog.processors.JSONRenderer()
    else:
        # Pretty console output for local dev
        renderer = structlog.dev.ConsoleRenderer(colors=True)

    structlog.configure(
        processors=[*shared_processors, renderer],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Also configure stdlib logging so third-party libs go through structlog
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)

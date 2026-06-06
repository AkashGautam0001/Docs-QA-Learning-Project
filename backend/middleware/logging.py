"""
backend/middleware/logging.py
─────────────────────────────────────────────────────────────────
Request/response logging middleware.

Attaches a unique request_id to every request so all log lines
for a single request can be correlated in production logs.
"""
from __future__ import annotations

import time
import uuid

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = structlog.get_logger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log every inbound request with method, path, status, and timing."""

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = str(uuid.uuid4())[:8]
        request.state.request_id = request_id

        start = time.perf_counter()
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        logger.info(
            "request_start",
            method=request.method,
            path=request.url.path,
        )

        try:
            response = await call_next(request)
        except Exception as exc:
            elapsed = round(time.perf_counter() - start, 3)
            logger.error("request_error", error=str(exc), elapsed=elapsed)
            raise

        elapsed = round(time.perf_counter() - start, 3)
        logger.info(
            "request_complete",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            elapsed=elapsed,
        )
        response.headers["X-Request-ID"] = request_id
        return response

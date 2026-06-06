"""
backend/api/routers/query.py
─────────────────────────────────────────────────────────────────
Query endpoints.

POST /query        → SSE streaming RAG answer with citations
POST /query/sync   → Non-streaming (for testing / simple clients)
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Request
from sse_starlette.sse import EventSourceResponse

from backend.api.dependencies import get_retrieval_pipeline
from backend.core.logging import get_logger
from backend.models.schemas import QueryRequest, QueryResponse, SSEEvent, SSEEventType
from backend.services.retrieval.pipeline import RetrievalPipeline

logger = get_logger(__name__)
router = APIRouter(prefix="/query", tags=["query"])


@router.post(
    "",
    summary="Stream a RAG answer with citations (SSE)",
)
async def stream_query(
    request:  Request,
    body:     QueryRequest,
    pipeline: RetrievalPipeline = Depends(get_retrieval_pipeline),
):
    """
    SSE streaming endpoint.

    Events:
      citation  → before answer, one per retrieved source chunk
      delta     → streaming text tokens
      metadata  → {cached, sources}
      cost      → token usage + USD
      done      → stream complete
      error     → on failure
    """
    request_id = getattr(request.state, "request_id", "?")
    logger.info("query_start", request_id=request_id, question=body.question[:80])

    async def generator():
        try:
            async for event in pipeline.stream(body):
                yield {"data": json.dumps(event.model_dump())}
        except Exception as exc:
            logger.error("query_stream_error", error=str(exc), request_id=request_id)
            error_event = SSEEvent(
                type=SSEEventType.error,
                data={"message": str(exc), "request_id": request_id},
            )
            yield {"data": json.dumps(error_event.model_dump())}

    return EventSourceResponse(
        generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control":     "no-cache",
            "X-Accel-Buffering": "no",
            "X-Request-ID":      request_id,
        },
    )


@router.post(
    "/sync",
    response_model=QueryResponse,
    summary="Non-streaming RAG answer (collects full stream internally)",
)
async def sync_query(
    body:     QueryRequest,
    pipeline: RetrievalPipeline = Depends(get_retrieval_pipeline),
):
    """
    Non-streaming wrapper around the streaming pipeline.
    Useful for evaluation, testing, and simple API clients.
    """
    from backend.models.schemas import Citation, CostSummary

    answer     = ""
    citations: list[Citation]    = []
    cost_data: dict | None       = None

    async for event in pipeline.stream(body):
        if event.type == SSEEventType.delta:
            answer += event.data.get("content", "")
        elif event.type == SSEEventType.citation:
            citations.append(Citation(**event.data))
        elif event.type == SSEEventType.cost:
            cost_data = event.data

    cost = CostSummary(**(cost_data or {}))

    return QueryResponse(
        answer=answer or "No answer generated.",
        citations=citations,
        question=body.question,
        cached=cost.cached,
        tokens_used=cost.total_tokens,
        cost_usd=cost.cost_usd,
        session_id=body.session_id,
    )

"""
backend/api/routers/admin.py
─────────────────────────────────────────────────────────────────
Health checks, system statistics, and cache management.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from openai import AsyncOpenAI

from backend.api.dependencies import (
    get_cost_tracker, get_document_store, get_openai_client,
    get_redis, get_semantic_cache, get_vector_store,
)
from backend.core.config import settings
from backend.models.schemas import HealthResponse, SystemStats
from backend.utils.cost_tracker import CostTracker
from backend.utils.document_store import DocumentStore
from backend.utils.semantic_cache import SemanticCache

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/health", response_model=HealthResponse)
async def health_check(
    redis=Depends(get_redis),
    openai: AsyncOpenAI = Depends(get_openai_client),
    store=Depends(get_vector_store),
):
    redis_ok = chroma_ok = openai_ok = False

    try:
        await redis.ping()
        redis_ok = True
    except Exception:
        pass

    try:
        chroma_ok = store.health_check()
    except Exception:
        pass

    try:
        await openai.models.list()
        openai_ok = True
    except Exception:
        pass

    status = "ok" if all([redis_ok, chroma_ok, openai_ok]) else "degraded"
    return HealthResponse(
        status=status,
        redis=redis_ok,
        chroma=chroma_ok,
        openai=openai_ok,
        env="production" if settings.is_production else "development",
    )


@router.get("/stats", response_model=SystemStats)
async def system_stats(
    doc_store:    DocumentStore = Depends(get_document_store),
    store=Depends(get_vector_store),
    cache: SemanticCache  = Depends(get_semantic_cache),
    tracker: CostTracker  = Depends(get_cost_tracker),
):
    cache_stats = await cache.stats()
    return SystemStats(
        total_documents=await doc_store.total_count(),
        total_chunks=store.total_chunks(),
        cache_entries=cache_stats.get("entries", 0),
        total_cost_usd=await tracker.get_total_cost(),
        total_queries=await tracker.get_total_queries(),
    )


@router.delete("/cache", summary="Clear semantic cache")
async def clear_cache(cache: SemanticCache = Depends(get_semantic_cache)):
    deleted = await cache.clear()
    return {"deleted_keys": deleted}


@router.get("/cache/stats", summary="Semantic cache statistics")
async def cache_stats(cache: SemanticCache = Depends(get_semantic_cache)):
    return await cache.stats()

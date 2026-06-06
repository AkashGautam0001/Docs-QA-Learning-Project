"""
backend/api/dependencies.py
─────────────────────────────────────────────────────────────────
FastAPI dependency injection container.

All shared resources (Redis pool, OpenAI client, services) are
created once and injected into route handlers via Depends().

Testing: override get_redis(), get_vector_store() etc. with mocks.
"""
from __future__ import annotations

from functools import lru_cache

from openai import AsyncOpenAI
from redis.asyncio import ConnectionPool, Redis

from backend.core.config import settings
from backend.services.evaluation.ragas_eval import RAGASEvaluator
from backend.services.ingestion.embedder import AsyncEmbedder, Embedder
from backend.services.ingestion.pipeline import IngestionPipeline
from backend.services.ingestion.vector_store import VectorStore
from backend.services.retrieval.pipeline import RetrievalPipeline
from backend.utils.cost_tracker import CostTracker
from backend.utils.document_store import DocumentStore
from backend.utils.semantic_cache import SemanticCache


# ── Singletons (created once) ─────────────────────────────────────

@lru_cache(maxsize=1)
def get_openai_client() -> AsyncOpenAI:
    return AsyncOpenAI(api_key=settings.openai_api_key)


@lru_cache(maxsize=1)
def get_redis_pool() -> ConnectionPool:
    return ConnectionPool.from_url(
        settings.redis_url,
        max_connections=20,
        decode_responses=False,
    )


@lru_cache(maxsize=1)
def get_vector_store() -> VectorStore:
    return VectorStore()


@lru_cache(maxsize=1)
def get_sync_embedder() -> Embedder:
    return Embedder()


# ── Per-request factories ─────────────────────────────────────────

def get_redis() -> Redis:
    return Redis(connection_pool=get_redis_pool())


def get_async_embedder() -> AsyncEmbedder:
    return AsyncEmbedder()


def get_semantic_cache() -> SemanticCache:
    return SemanticCache(redis=get_redis(), openai=get_openai_client())


def get_cost_tracker() -> CostTracker:
    return CostTracker(redis=get_redis())


def get_document_store() -> DocumentStore:
    return DocumentStore(redis=get_redis())


def get_ingestion_pipeline() -> IngestionPipeline:
    return IngestionPipeline(
        store=get_vector_store(),
        embedder=get_sync_embedder(),
    )


def get_retrieval_pipeline() -> RetrievalPipeline:
    return RetrievalPipeline(
        store=get_vector_store(),
        embedder=get_async_embedder(),
        cache=get_semantic_cache(),
        cost_tracker=get_cost_tracker(),
    )


def get_ragas_evaluator() -> RAGASEvaluator:
    return RAGASEvaluator(pipeline=get_retrieval_pipeline())

"""
backend/services/ingestion/embedder.py
─────────────────────────────────────────────────────────────────
OpenAI embeddings with batching, in-memory cache, and retry.

Production practices:
  • Batch up to 2048 texts per API call
  • MD5 hash cache (never re-embed identical text)
  • L2 normalise (cosine sim → dot product = faster search)
  • Exponential backoff retry on rate-limit errors
  • Token usage tracking
"""
from __future__ import annotations

import hashlib
import logging
from typing import Sequence

import numpy as np
from openai import AsyncOpenAI, OpenAI, RateLimitError, APIError
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
    before_sleep_log,
)

from backend.core.config import settings

logger = logging.getLogger(__name__)

_MAX_BATCH = 2048


def _hash(text: str) -> str:
    return hashlib.md5(text.encode()).hexdigest()


def _l2_normalise(vectors: list[list[float]]) -> list[list[float]]:
    result = []
    for v in vectors:
        arr = np.array(v, dtype=np.float32)
        norm = np.linalg.norm(arr)
        result.append((arr / norm if norm > 0 else arr).tolist())
    return result


class Embedder:
    """
    Synchronous embedder for ingestion pipeline.
    """

    def __init__(self, model: str | None = None):
        self.model = model or settings.embedding_model
        self._client = OpenAI(api_key=settings.openai_api_key)
        self._cache: dict[str, list[float]] = {}
        self.total_tokens: int = 0

    @retry(
        retry=retry_if_exception_type((RateLimitError, APIError)),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    def _api_call(self, texts: list[str]) -> list[list[float]]:
        resp = self._client.embeddings.create(model=self.model, input=texts)
        self.total_tokens += resp.usage.total_tokens
        return [e.embedding for e in sorted(resp.data, key=lambda e: e.index)]

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        texts = list(texts)
        if not texts:
            return []

        results: dict[int, list[float]] = {}
        to_embed: list[tuple[int, str]] = []

        for i, t in enumerate(texts):
            h = _hash(t)
            if h in self._cache:
                results[i] = self._cache[h]
            else:
                to_embed.append((i, t))

        if to_embed:
            indices, raw = zip(*to_embed)
            raw = list(raw)
            flat: list[list[float]] = []
            for start in range(0, len(raw), _MAX_BATCH):
                batch_vecs = self._api_call(raw[start : start + _MAX_BATCH])
                flat.extend(_l2_normalise(batch_vecs))
            for idx, text, vec in zip(indices, raw, flat):
                self._cache[_hash(text)] = vec
                results[idx] = vec

        return [results[i] for i in range(len(texts))]

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]

    @property
    def dimensions(self) -> int:
        return {"text-embedding-3-small": 1536, "text-embedding-3-large": 3072}.get(
            self.model, 1536
        )


class AsyncEmbedder:
    """
    Async embedder for query-time (non-blocking).
    """

    def __init__(self, model: str | None = None):
        self.model = model or settings.embedding_model
        self._client = AsyncOpenAI(api_key=settings.openai_api_key)

    @retry(
        retry=retry_if_exception_type((RateLimitError, APIError)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=1, max=10),
        reraise=True,
    )
    async def embed_one(self, text: str) -> list[float]:
        resp = await self._client.embeddings.create(model=self.model, input=text)
        vec = resp.data[0].embedding
        arr = np.array(vec, dtype=np.float32)
        norm = np.linalg.norm(arr)
        return (arr / norm if norm > 0 else arr).tolist()

"""
backend/utils/semantic_cache.py
─────────────────────────────────────────────────────────────────
Redis-backed semantic cache using embedding cosine similarity.

Cache hit saves ~100% of LLM cost for repeated/rephrased questions.
Threshold 0.92 catches paraphrases without false positives.
"""
from __future__ import annotations

import hashlib
import json
import logging

import numpy as np
from openai import AsyncOpenAI
from redis.asyncio import Redis
from tenacity import retry, stop_after_attempt, wait_exponential

from backend.core.config import settings

logger = logging.getLogger(__name__)

_EMBED_KEY   = "semcache:embeddings"
_ANSWER_KEY  = "semcache:answers"
_QUERY_KEY   = "semcache:queries"
_CITATION_KEY = "semcache:citations"


def _cosine_sim(a: list[float], b: list[float]) -> float:
    va, vb = np.array(a, dtype=np.float32), np.array(b, dtype=np.float32)
    d = np.linalg.norm(va) * np.linalg.norm(vb)
    return float(np.dot(va, vb) / d) if d > 0 else 0.0


def _qhash(query: str) -> str:
    return hashlib.sha256(query.lower().strip().encode()).hexdigest()[:16]


class SemanticCache:
    def __init__(self, redis: Redis, openai: AsyncOpenAI):
        self._redis   = redis
        self._openai  = openai
        self._threshold = settings.semantic_cache_threshold
        self._ttl       = settings.cache_ttl_seconds

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8))
    async def _embed(self, text: str) -> list[float]:
        resp = await self._openai.embeddings.create(
            model=settings.embedding_model, input=text
        )
        return resp.data[0].embedding

    async def get(self, query: str) -> tuple[str, list[dict]] | None:
        """
        Returns (answer, citations) if cache hit, else None.
        """
        try:
            qemb = await self._embed(query)
            raw  = await self._redis.hgetall(_EMBED_KEY)
            if not raw:
                return None

            best_sim  = 0.0
            best_hash = None

            for h, emb_json in raw.items():
                sim = _cosine_sim(qemb, json.loads(emb_json))
                if sim > best_sim:
                    best_sim  = sim
                    best_hash = h.decode() if isinstance(h, bytes) else h

            if best_sim >= self._threshold and best_hash:
                answer    = await self._redis.hget(_ANSWER_KEY,  best_hash)
                cit_raw   = await self._redis.hget(_CITATION_KEY, best_hash)
                if answer:
                    citations = json.loads(cit_raw or "[]")
                    logger.info("cache_hit sim=%.4f query=%r", best_sim, query[:60])
                    return answer.decode(), citations

            return None
        except Exception as exc:
            logger.warning("cache.get error: %s", exc)
            return None

    async def set(self, query: str, answer: str, citations: list[dict]) -> None:
        try:
            emb = await self._embed(query)
            h   = _qhash(query)
            pipe = self._redis.pipeline()
            pipe.hset(_EMBED_KEY,    h, json.dumps(emb))
            pipe.hset(_ANSWER_KEY,   h, answer)
            pipe.hset(_QUERY_KEY,    h, query)
            pipe.hset(_CITATION_KEY, h, json.dumps(citations))
            pipe.expire(_EMBED_KEY,    self._ttl)
            pipe.expire(_ANSWER_KEY,   self._ttl)
            pipe.expire(_QUERY_KEY,    self._ttl)
            pipe.expire(_CITATION_KEY, self._ttl)
            await pipe.execute()
        except Exception as exc:
            logger.warning("cache.set error: %s", exc)

    async def clear(self) -> int:
        n = await self._redis.delete(_EMBED_KEY, _ANSWER_KEY, _QUERY_KEY, _CITATION_KEY)
        logger.info("cache cleared: %d keys", n)
        return n

    async def stats(self) -> dict:
        try:
            return {
                "entries":   await self._redis.hlen(_EMBED_KEY),
                "threshold": self._threshold,
                "ttl_secs":  self._ttl,
            }
        except Exception:
            return {"entries": 0, "error": "redis unavailable"}

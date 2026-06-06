"""
backend/utils/cost_tracker.py
─────────────────────────────────────────────────────────────────
Token usage and cost tracking per request, session, and daily.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from redis.asyncio import Redis

from backend.core.config import settings
from backend.models.schemas import CostSummary

logger = logging.getLogger(__name__)


def compute_cost(prompt_tokens: int, completion_tokens: int) -> float:
    return round(
        prompt_tokens     / 1_000_000 * settings.cost_per_1m_input_tokens +
        completion_tokens / 1_000_000 * settings.cost_per_1m_output_tokens,
        8,
    )


class CostTracker:
    def __init__(self, redis: Redis):
        self._redis = redis

    async def record(
        self,
        prompt_tokens: int,
        completion_tokens: int,
        session_id: str | None,
        cached: bool = False,
    ) -> CostSummary:
        cost = 0.0 if cached else compute_cost(prompt_tokens, completion_tokens)
        total = prompt_tokens + completion_tokens

        summary = CostSummary(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total,
            cost_usd=cost,
            model=settings.chat_model,
            cached=cached,
        )

        try:
            pipe = self._redis.pipeline()
            if session_id:
                sk = f"costs:session:{session_id}"
                pipe.hincrbyfloat(sk, "total_cost_usd", cost)
                pipe.hincrby(sk, "total_tokens", total)
                pipe.hincrby(sk, "queries", 1)
                pipe.expire(sk, 86400 * 30)

            dk = f"costs:daily:{datetime.now(timezone.utc).strftime('%Y-%m-%d')}"
            pipe.hincrbyfloat(dk, "total_cost_usd", cost)
            pipe.hincrby(dk, "total_tokens", total)
            pipe.hincrby(dk, "queries", 1)
            pipe.expire(dk, 86400 * 90)
            await pipe.execute()
        except Exception as exc:
            logger.warning("cost_tracker.record error: %s", exc)

        logger.info(
            "cost_recorded cached=%s tokens=%d cost=%.6f session=%s",
            cached, total, cost, session_id,
        )
        return summary

    async def get_total_cost(self) -> float:
        """Sum all daily cost keys."""
        try:
            keys = []
            async for k in self._redis.scan_iter("costs:daily:*"):
                keys.append(k)
            total = 0.0
            for k in keys:
                v = await self._redis.hget(k, "total_cost_usd")
                if v:
                    total += float(v)
            return round(total, 6)
        except Exception:
            return 0.0

    async def get_total_queries(self) -> int:
        try:
            total = 0
            async for k in self._redis.scan_iter("costs:daily:*"):
                v = await self._redis.hget(k, "queries")
                if v:
                    total += int(v)
            return total
        except Exception:
            return 0

"""
backend/services/retrieval/pipeline.py
─────────────────────────────────────────────────────────────────
RAG retrieval pipeline — embed → vector search → cache → LLM stream.

Usage
─────
pipeline = RetrievalPipeline(store, embedder, cache, cost_tracker)
async for event in pipeline.stream(query_request):
    ...   # yields SSEEvent objects
"""
from __future__ import annotations

from openai import AsyncOpenAI

from backend.core.config import settings
from backend.core.logging import get_logger
from backend.models.schemas import (
    Citation, QueryRequest, SSEEvent, SSEEventType,
)
from backend.services.ingestion.embedder import AsyncEmbedder
from backend.services.ingestion.vector_store import VectorStore
from backend.utils.cost_tracker import CostTracker
from backend.utils.semantic_cache import SemanticCache

logger = get_logger(__name__)

_SYSTEM_PROMPT = (
    "You are a helpful assistant. Answer the user's question based strictly on "
    "the provided context passages. If the context does not contain enough "
    "information, say so clearly rather than making up an answer. "
    "Cite specific page numbers when making factual claims."
)


class RetrievalPipeline:
    """
    Full RAG pipeline: semantic cache → embed → search → stream LLM.

    Yields SSEEvent objects in this order:
      citation  — one per retrieved chunk (before answer)
      delta     — streamed LLM tokens
      metadata  — {cached: bool, sources: int}
      cost      — token usage + USD
      done      — end of stream
    """

    def __init__(
        self,
        store: VectorStore,
        embedder: AsyncEmbedder,
        cache: SemanticCache,
        cost_tracker: CostTracker,
    ):
        self._store        = store
        self._embedder     = embedder
        self._cache        = cache
        self._tracker      = cost_tracker
        self._openai       = AsyncOpenAI(api_key=settings.openai_api_key)

    async def stream(self, request: QueryRequest):
        """Async generator — yields SSEEvent objects."""
        question   = request.question
        doc_ids    = request.doc_ids
        top_k      = request.top_k or settings.top_k
        session_id = request.session_id

        # 1. Semantic cache check
        cached_result = await self._cache.get(question)
        if cached_result:
            answer, raw_citations = cached_result
            for cit in raw_citations:
                yield SSEEvent(type=SSEEventType.citation, data=cit)
            for piece in _split(answer):
                yield SSEEvent(type=SSEEventType.delta, data={"content": piece})
            yield SSEEvent(
                type=SSEEventType.metadata,
                data={"cached": True, "sources": len(raw_citations)},
            )
            cost = await self._tracker.record(0, 0, session_id, cached=True)
            yield SSEEvent(type=SSEEventType.cost, data=cost.model_dump())
            yield SSEEvent(type=SSEEventType.done, data={})
            return

        # 2. Embed query
        query_embedding = await self._embedder.embed_one(question)

        # 3. Vector search
        results = self._store.search(query_embedding, k=top_k, doc_ids=doc_ids)

        # 4. Yield citations
        citations: list[Citation] = []
        for r in results:
            cit = Citation(
                doc_id=r.doc_id,
                filename=r.filename,
                chunk_index=r.chunk_index,
                page=r.page,
                similarity=round(r.similarity, 4),
                excerpt=r.excerpt,
            )
            citations.append(cit)
            yield SSEEvent(type=SSEEventType.citation, data=cit.model_dump())

        # 5. Build context + messages
        context  = _build_context(results)
        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user",   "content": f"Context:\n{context}\n\nQuestion: {question}"},
        ]

        # 6. Stream LLM
        full_answer     = ""
        prompt_tokens   = 0
        output_tokens   = 0

        stream = await self._openai.chat.completions.create(
            model=settings.chat_model,
            messages=messages,
            max_tokens=settings.max_tokens,
            temperature=settings.temperature,
            stream=True,
            stream_options={"include_usage": True},
        )

        async for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                token = chunk.choices[0].delta.content
                full_answer += token
                yield SSEEvent(type=SSEEventType.delta, data={"content": token})
            if chunk.usage:
                prompt_tokens = chunk.usage.prompt_tokens
                output_tokens = chunk.usage.completion_tokens

        # 7. Metadata + cost
        yield SSEEvent(
            type=SSEEventType.metadata,
            data={"cached": False, "sources": len(results)},
        )
        cost = await self._tracker.record(prompt_tokens, output_tokens, session_id)
        yield SSEEvent(type=SSEEventType.cost, data=cost.model_dump())

        # 8. Cache result for future requests
        await self._cache.set(
            question,
            full_answer,
            [c.model_dump() for c in citations],
        )

        yield SSEEvent(type=SSEEventType.done, data={})


def _build_context(results) -> str:
    parts = []
    for i, r in enumerate(results, 1):
        parts.append(f"[{i}] {r.filename} (page {r.page}):\n{r.text}")
    return "\n\n".join(parts)


def _split(text: str, size: int = 60) -> list[str]:
    """Yield cached answer in small pieces to simulate streaming."""
    return [text[i : i + size] for i in range(0, len(text), size)] or [""]

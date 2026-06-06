"""
backend/services/ingestion/pipeline.py
─────────────────────────────────────────────────────────────────
Ingestion orchestrator: bytes → chunks → embeddings → ChromaDB.

Usage
─────
pipeline = IngestionPipeline(store, embedder)
result   = await pipeline.ingest(file_bytes, filename="report.pdf")
"""
from __future__ import annotations

import asyncio
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from backend.core.logging import get_logger
from backend.models.schemas import DocumentStatus, IngestionResult
from backend.services.ingestion.chunker import RecursiveChunker
from backend.services.ingestion.embedder import Embedder
from backend.services.ingestion.loader import DocumentLoader
from backend.services.ingestion.vector_store import VectorStore

logger = get_logger(__name__)

# Shared thread pool for CPU-bound chunking/embedding work
_EXECUTOR = ThreadPoolExecutor(max_workers=4)


class IngestionPipeline:
    """
    Orchestrates the full ingestion flow:
      1. Load raw text from bytes (PDF/TXT/DOCX)
      2. Chunk with RecursiveChunker
      3. Embed all chunks (batched, cached)
      4. Upsert to ChromaDB

    All CPU/IO heavy work runs in a thread pool so the FastAPI
    event loop stays unblocked for other requests.
    """

    def __init__(self, store: VectorStore, embedder: Embedder):
        self._store   = store
        self._embedder = embedder
        self._loader  = DocumentLoader()
        self._chunker = RecursiveChunker()

    async def ingest(
        self,
        file_bytes: bytes,
        filename: str,
        doc_id: str | None = None,
    ) -> IngestionResult:
        """
        Full async ingestion pipeline.

        Returns IngestionResult with stats.
        Raises on failure (caller logs + stores DocumentStatus.failed).
        """
        doc_id = doc_id or str(uuid.uuid4())
        start  = time.perf_counter()

        logger.info("ingestion_start", doc_id=doc_id, filename=filename, size_bytes=len(file_bytes))

        loop = asyncio.get_event_loop()

        # 1. Load (runs in thread — pypdf is blocking)
        pages = await loop.run_in_executor(
            _EXECUTOR,
            self._loader.load_bytes,
            file_bytes,
            filename,
        )

        if not pages:
            raise ValueError(f"No text could be extracted from {filename!r}")

        page_count = max(p.page_number for p in pages)

        # 2. Chunk (CPU-bound)
        chunks = await loop.run_in_executor(
            _EXECUTOR,
            self._chunker.chunk_pages,
            pages,
            doc_id,
        )

        if not chunks:
            raise ValueError(f"No chunks produced from {filename!r}")

        logger.info("chunking_done", doc_id=doc_id, chunks=len(chunks))

        # 3. Embed (network I/O — thread pool for sync OpenAI client)
        tokens_before = self._embedder.total_tokens
        embeddings = await loop.run_in_executor(
            _EXECUTOR,
            self._embedder.embed,
            [c.text for c in chunks],
        )
        tokens_used = self._embedder.total_tokens - tokens_before

        # 4. Store
        await loop.run_in_executor(
            _EXECUTOR,
            lambda: self._store.upsert_chunks(chunks, embeddings, doc_id, filename),
        )

        elapsed = time.perf_counter() - start
        logger.info(
            "ingestion_complete",
            doc_id=doc_id,
            chunks=len(chunks),
            pages=page_count,
            elapsed=round(elapsed, 2),
            tokens=tokens_used,
        )

        return IngestionResult(
            doc_id=doc_id,
            filename=filename,
            chunks=len(chunks),
            pages=page_count,
            strategy="recursive",
            elapsed_secs=round(elapsed, 2),
            tokens_used=tokens_used,
        )

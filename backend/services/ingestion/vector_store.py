"""
backend/services/ingestion/vector_store.py
─────────────────────────────────────────────────────────────────
ChromaDB vector store wrapper — ingestion + retrieval in one class.

Design
──────
• PersistentClient: survives process restarts, no external service
• Upsert-based: re-ingesting same doc is idempotent
• Rich metadata: every chunk stores doc_id, filename, page, strategy
• Search returns structured SearchResult objects (never raw dicts)
• Metadata filtering: narrow search to specific doc_ids
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings

from backend.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    text:        str
    doc_id:      str
    filename:    str
    page:        int
    chunk_index: int
    distance:    float        # cosine distance (lower = more similar)
    chroma_id:   str = ""

    @property
    def similarity(self) -> float:
        return max(0.0, 1.0 - self.distance)

    @property
    def excerpt(self) -> str:
        return self.text[:200]


class VectorStore:
    """
    ChromaDB vector store for document Q&A.

    Single collection stores all documents.
    Documents are distinguished by doc_id metadata field.
    """

    def __init__(
        self,
        persist_dir: str | None = None,
        collection_name: str | None = None,
    ):
        self._persist_dir      = persist_dir      or settings.chroma_persist_dir
        self._collection_name  = collection_name  or settings.chroma_collection_name

        settings.chroma_persist_path.mkdir(parents=True, exist_ok=True)

        self._client = chromadb.PersistentClient(
            path=self._persist_dir,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._col = self._client.get_or_create_collection(
            name=self._collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(
            "VectorStore ready | collection=%s | chunks=%d",
            self._collection_name,
            self._col.count(),
        )

    # ── ingestion ─────────────────────────────────────────────

    def upsert_chunks(
        self,
        chunks: list,       # list[Chunk] — avoid circular import
        embeddings: list[list[float]],
        doc_id: str,
        filename: str,
    ) -> int:
        """
        Upsert chunks with their embeddings into ChromaDB.
        Idempotent: safe to call multiple times for the same doc.
        """
        if not chunks:
            return 0

        batch_size = 256
        stored = 0

        for start in range(0, len(chunks), batch_size):
            batch_c = chunks[start : start + batch_size]
            batch_e = embeddings[start : start + batch_size]

            ids  = [f"{doc_id}__chunk_{c.chunk_index}" for c in batch_c]
            docs = [c.text for c in batch_c]
            metas = [
                {
                    "doc_id":      doc_id,
                    "filename":    filename,
                    "page":        c.page,
                    "chunk_index": c.chunk_index,
                    "strategy":    c.metadata.get("strategy", "recursive"),
                    "token_count": c.token_count,
                }
                for c in batch_c
            ]

            self._col.upsert(
                ids=ids,
                embeddings=batch_e,
                documents=docs,
                metadatas=metas,
            )
            stored += len(batch_c)

        logger.info("Upserted %d chunks for doc_id=%s", stored, doc_id)
        return stored

    # ── retrieval ─────────────────────────────────────────────

    def search(
        self,
        query_embedding: list[float],
        k: int | None = None,
        doc_ids: list[str] | None = None,
    ) -> list[SearchResult]:
        """
        Similarity search.

        Parameters
        ----------
        query_embedding : L2-normalised embedding of the query
        k               : Number of results (default: settings.top_k)
        doc_ids         : Filter to specific documents (None = all)
        """
        k = k or settings.top_k
        n = min(k, self._col.count() or 1)
        if n == 0:
            return []

        kwargs: dict[str, Any] = {
            "query_embeddings": [query_embedding],
            "n_results": n,
            "include": ["documents", "metadatas", "distances"],
        }

        if doc_ids and len(doc_ids) == 1:
            kwargs["where"] = {"doc_id": doc_ids[0]}
        elif doc_ids:
            kwargs["where"] = {"doc_id": {"$in": doc_ids}}

        raw = self._col.query(**kwargs)

        results = []
        for doc, meta, dist, cid in zip(
            raw["documents"][0],
            raw["metadatas"][0],
            raw["distances"][0],
            raw["ids"][0],
        ):
            results.append(
                SearchResult(
                    text=doc,
                    doc_id=meta.get("doc_id", ""),
                    filename=meta.get("filename", ""),
                    page=meta.get("page", 0),
                    chunk_index=meta.get("chunk_index", 0),
                    distance=float(dist),
                    chroma_id=cid,
                )
            )

        results.sort(key=lambda r: r.distance)
        return results

    # ── document management ───────────────────────────────────

    def delete_document(self, doc_id: str) -> int:
        existing = self._col.get(where={"doc_id": doc_id})
        if existing["ids"]:
            self._col.delete(ids=existing["ids"])
            logger.info("Deleted %d chunks for doc_id=%s", len(existing["ids"]), doc_id)
            return len(existing["ids"])
        return 0

    def list_documents(self) -> list[dict]:
        """Return one record per unique doc_id."""
        all_meta = self._col.get(include=["metadatas"])["metadatas"] or []
        seen: dict[str, dict] = {}
        for m in all_meta:
            did = m.get("doc_id", "")
            if did not in seen:
                seen[did] = {"doc_id": did, "filename": m.get("filename", ""), "chunks": 0}
            seen[did]["chunks"] += 1
        return list(seen.values())

    def document_chunk_count(self, doc_id: str) -> int:
        return len(self._col.get(where={"doc_id": doc_id})["ids"])

    def total_chunks(self) -> int:
        return self._col.count()

    def health_check(self) -> bool:
        try:
            self._col.count()
            return True
        except Exception:
            return False

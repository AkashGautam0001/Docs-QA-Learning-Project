"""
backend/utils/document_store.py
─────────────────────────────────────────────────────────────────
Redis-backed document registry.

ChromaDB stores chunk vectors. This store tracks document-level
metadata: filename, status, upload time, page count, size.
Redis Hash: docs:{doc_id} → {filename, status, ...}
Redis Set:  docs:all     → {doc_id, ...}
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from redis.asyncio import Redis

from backend.models.schemas import DocumentRecord, DocumentStatus

logger = logging.getLogger(__name__)

_ALL_KEY = "docs:all"


def _doc_key(doc_id: str) -> str:
    return f"docs:{doc_id}"


class DocumentStore:
    def __init__(self, redis: Redis):
        self._redis = redis

    async def create(
        self,
        doc_id: str,
        filename: str,
        size_bytes: int = 0,
    ) -> DocumentRecord:
        record = DocumentRecord(
            doc_id=doc_id,
            filename=filename,
            status=DocumentStatus.pending,
            upload_time=datetime.now(timezone.utc).isoformat(),
            size_bytes=size_bytes,
        )
        pipe = self._redis.pipeline()
        pipe.hset(_doc_key(doc_id), mapping={
            "filename":    record.filename,
            "status":      record.status.value,
            "upload_time": record.upload_time,
            "size_bytes":  record.size_bytes,
            "chunk_count": 0,
            "page_count":  0,
        })
        pipe.sadd(_ALL_KEY, doc_id)
        await pipe.execute()
        return record

    async def update_status(
        self,
        doc_id: str,
        status: DocumentStatus,
        chunk_count: int = 0,
        page_count: int = 0,
    ) -> None:
        await self._redis.hset(_doc_key(doc_id), mapping={
            "status":      status.value,
            "chunk_count": chunk_count,
            "page_count":  page_count,
        })

    async def get(self, doc_id: str) -> DocumentRecord | None:
        data = await self._redis.hgetall(_doc_key(doc_id))
        if not data:
            return None
        d = {k.decode(): v.decode() for k, v in data.items()}
        return DocumentRecord(
            doc_id=doc_id,
            filename=d.get("filename", ""),
            status=DocumentStatus(d.get("status", "pending")),
            chunk_count=int(d.get("chunk_count", 0)),
            page_count=int(d.get("page_count", 0)),
            upload_time=d.get("upload_time", ""),
            size_bytes=int(d.get("size_bytes", 0)),
        )

    async def list_all(self) -> list[DocumentRecord]:
        doc_ids = await self._redis.smembers(_ALL_KEY)
        records = []
        for did in doc_ids:
            r = await self.get(did.decode())
            if r:
                records.append(r)
        records.sort(key=lambda r: r.upload_time, reverse=True)
        return records

    async def delete(self, doc_id: str) -> bool:
        pipe = self._redis.pipeline()
        pipe.delete(_doc_key(doc_id))
        pipe.srem(_ALL_KEY, doc_id)
        results = await pipe.execute()
        return bool(results[0])

    async def total_count(self) -> int:
        return await self._redis.scard(_ALL_KEY)

"""
backend/api/routers/documents.py
─────────────────────────────────────────────────────────────────
Document management endpoints.

POST   /documents/upload  → upload + async ingest PDF
GET    /documents         → list all documents
GET    /documents/{id}    → get single document
DELETE /documents/{id}    → delete document + all chunks
"""
from __future__ import annotations

import asyncio
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from backend.api.dependencies import get_document_store, get_ingestion_pipeline, get_vector_store
from backend.core.logging import get_logger
from backend.models.schemas import DocumentRecord, DocumentStatus, IngestionResult
from backend.services.ingestion.loader import DocumentLoader
from backend.services.ingestion.pipeline import IngestionPipeline
from backend.services.ingestion.vector_store import VectorStore
from backend.utils.document_store import DocumentStore
from backend.core.config import settings

logger   = get_logger(__name__)
router   = APIRouter(prefix="/documents", tags=["documents"])
_loader  = DocumentLoader()
_ingestion_tasks: set[asyncio.Task] = set()


@router.post(
    "/upload",
    response_model=DocumentRecord,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload and ingest a document",
)
async def upload_document(
    file: UploadFile = File(...),
    doc_store: DocumentStore = Depends(get_document_store),
    pipeline:  IngestionPipeline = Depends(get_ingestion_pipeline),
):
    """
    Upload a PDF (or TXT/DOCX).

    Processing is async — the endpoint returns immediately with
    status=processing. Poll GET /documents/{id} for status=ready.
    """
    # Validate file type
    if file.content_type not in {
        "application/pdf",
        "text/plain",
        "text/markdown",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    } and not (file.filename or "").lower().endswith(
        tuple(_loader.supported_extensions)
    ):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file type. Allowed: {_loader.supported_extensions}",
        )

    # Validate size
    file_bytes = await file.read()
    max_bytes  = settings.max_upload_size_mb * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Max size: {settings.max_upload_size_mb}MB",
        )

    doc_id = str(uuid.uuid4())
    record = await doc_store.create(
        doc_id=doc_id,
        filename=file.filename or "unknown.pdf",
        size_bytes=len(file_bytes),
    )

    # Background ingestion — non-blocking
    task = asyncio.create_task(
        _run_ingestion(
            pipeline=pipeline,
            doc_store=doc_store,
            file_bytes=file_bytes,
            filename=file.filename or "unknown.pdf",
            doc_id=doc_id,
        ),
        name=f"ingest-{doc_id}",
    )
    _ingestion_tasks.add(task)
    task.add_done_callback(_ingestion_tasks.discard)

    logger.info("upload_accepted", doc_id=doc_id, filename=file.filename)
    return record


@router.get(
    "",
    response_model=list[DocumentRecord],
    summary="List all documents",
)
async def list_documents(
    doc_store: DocumentStore = Depends(get_document_store),
):
    return await doc_store.list_all()


@router.get(
    "/{doc_id}",
    response_model=DocumentRecord,
    summary="Get a document by ID",
)
async def get_document(
    doc_id: str,
    doc_store: DocumentStore = Depends(get_document_store),
):
    record = await doc_store.get(doc_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Document {doc_id!r} not found")
    return record


@router.delete(
    "/{doc_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a document and all its chunks",
)
async def delete_document(
    doc_id: str,
    doc_store: DocumentStore = Depends(get_document_store),
    vector_store: VectorStore = Depends(get_vector_store),
):
    record = await doc_store.get(doc_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Document {doc_id!r} not found")

    chunks_deleted = vector_store.delete_document(doc_id)
    await doc_store.delete(doc_id)
    logger.info("document_deleted", doc_id=doc_id, chunks=chunks_deleted)


# ── background task ───────────────────────────────────────────────

async def _run_ingestion(
    pipeline: IngestionPipeline,
    doc_store: DocumentStore,
    file_bytes: bytes,
    filename: str,
    doc_id: str,
) -> None:
    """Background task: ingest document, update status."""
    await doc_store.update_status(doc_id, DocumentStatus.processing)
    try:
        result: IngestionResult = await pipeline.ingest(file_bytes, filename, doc_id)
        await doc_store.update_status(
            doc_id,
            DocumentStatus.ready,
            chunk_count=result.chunks,
            page_count=result.pages,
        )
        logger.info("ingestion_success", doc_id=doc_id, chunks=result.chunks)
    except Exception as exc:
        logger.error("ingestion_failed", doc_id=doc_id, error=str(exc))
        await doc_store.update_status(doc_id, DocumentStatus.failed)

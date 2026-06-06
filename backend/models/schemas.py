"""
backend/models/schemas.py
─────────────────────────────────────────────────────────────────
All API request/response models and internal data types.

Design rule: the API contract lives here.
Never use raw dicts in route handlers.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


# ── Document models ───────────────────────────────────────────────

class DocumentStatus(str, Enum):
    pending    = "pending"
    processing = "processing"
    ready      = "ready"
    failed     = "failed"


class DocumentMetadata(BaseModel):
    """Stored alongside every chunk in ChromaDB."""
    doc_id:        str
    filename:      str
    page:          int = 0
    chunk_index:   int = 0
    strategy:      str = "recursive"
    total_chunks:  int = 0
    upload_time:   str = Field(default_factory=lambda: datetime.utcnow().isoformat())


class DocumentRecord(BaseModel):
    """Returned when listing/getting documents."""
    doc_id:       str
    filename:     str
    status:       DocumentStatus
    chunk_count:  int = 0
    upload_time:  str
    size_bytes:   int = 0
    page_count:   int = 0


class IngestionResult(BaseModel):
    doc_id:        str
    filename:      str
    chunks:        int
    pages:         int
    strategy:      str
    elapsed_secs:  float
    tokens_used:   int


# ── Query models ──────────────────────────────────────────────────

class Citation(BaseModel):
    """Source citation for a retrieved chunk."""
    doc_id:      str
    filename:    str
    chunk_index: int
    page:        int
    similarity:  float
    excerpt:     str   # first 200 chars of the chunk


class QueryRequest(BaseModel):
    question:   str = Field(..., min_length=3, max_length=2000)
    doc_ids:    list[str] | None = None   # None = search all docs
    top_k:      int | None = None
    session_id: str | None = None

    @field_validator("question")
    @classmethod
    def question_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Question must not be empty")
        return v.strip()


class QueryResponse(BaseModel):
    """Non-streaming response (for /query/sync)."""
    answer:       str
    citations:    list[Citation]
    question:     str
    cached:       bool = False
    tokens_used:  int = 0
    cost_usd:     float = 0.0
    session_id:   str | None = None


# ── SSE event models ──────────────────────────────────────────────

class SSEEventType(str, Enum):
    delta     = "delta"
    citation  = "citation"
    metadata  = "metadata"
    cost      = "cost"
    error     = "error"
    done      = "done"


class SSEEvent(BaseModel):
    type: SSEEventType
    data: Any


class CostSummary(BaseModel):
    prompt_tokens:     int = 0
    completion_tokens: int = 0
    total_tokens:      int = 0
    cost_usd:          float = 0.0
    model:             str = ""
    cached:            bool = False


# ── Evaluation models ─────────────────────────────────────────────

class EvalQuestion(BaseModel):
    question:      str
    ground_truth:  str
    doc_filename:  str | None = None


class EvalMetrics(BaseModel):
    faithfulness:      float
    answer_relevancy:  float
    context_precision: float
    context_recall:    float


class EvalReport(BaseModel):
    run_id:       str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    timestamp:    str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    num_questions: int
    metrics:      EvalMetrics
    per_question: list[dict] = Field(default_factory=list)


# ── Admin / health ────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status:  Literal["ok", "degraded"]
    redis:   bool
    chroma:  bool
    openai:  bool
    version: str = "1.0.0"
    env:     str = "development"


class SystemStats(BaseModel):
    total_documents: int
    total_chunks:    int
    cache_entries:   int
    total_cost_usd:  float
    total_queries:   int

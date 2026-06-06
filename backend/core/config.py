"""
backend/core/config.py
─────────────────────────────────────────────────────────────────
Central configuration — single source of truth.
Every value is overridable via environment variable or .env file.
Never hardcode values anywhere else in the codebase.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ── OpenAI ────────────────────────────────────────────────
    openai_api_key: str = Field(default="sk-placeholder")
    embedding_model: str = Field(default="text-embedding-3-small")
    chat_model: str = Field(default="gpt-4o-mini")
    max_tokens: int = Field(default=1024, ge=64, le=4096)
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)

    # ── ChromaDB ──────────────────────────────────────────────
    chroma_persist_dir: str = Field(default="./chroma_db")
    chroma_collection_name: str = Field(default="docqa_chunks")

    # ── Redis ─────────────────────────────────────────────────
    redis_url: str = Field(default="redis://localhost:6379")
    semantic_cache_threshold: float = Field(default=0.92, ge=0.0, le=1.0)
    cache_ttl_seconds: int = Field(default=86400)

    # ── Ingestion ─────────────────────────────────────────────
    max_upload_size_mb: int = Field(default=50, ge=1, le=200)
    chunk_size: int = Field(default=512, ge=64, le=2048)
    chunk_overlap: int = Field(default=64, ge=0, le=512)
    chunking_strategy: str = Field(default="recursive")

    # ── Retrieval ─────────────────────────────────────────────
    top_k: int = Field(default=5, ge=1, le=20)
    max_context_tokens: int = Field(default=6000)

    # ── Cost tracking ─────────────────────────────────────────
    cost_per_1m_input_tokens: float = Field(default=0.15)
    cost_per_1m_output_tokens: float = Field(default=0.60)

    # ── Server ────────────────────────────────────────────────
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000)
    allowed_origins: list[str] = Field(
        default=["http://localhost:8501", "http://localhost:3000"]
    )
    log_level: str = Field(default="INFO")

    # ── Environment detection ─────────────────────────────────
    railway_environment: str | None = Field(default=None)

    @property
    def is_production(self) -> bool:
        return self.railway_environment == "production"

    @property
    def chroma_persist_path(self) -> Path:
        return Path(self.chroma_persist_dir)

    @field_validator("chunk_overlap")
    @classmethod
    def overlap_less_than_size(cls, v: int, info) -> int:
        # Can't validate against chunk_size here easily in v2,
        # but we guard at runtime in the chunker
        return v

    @field_validator("chunking_strategy")
    @classmethod
    def valid_strategy(cls, v: str) -> str:
        allowed = {"fixed_size", "recursive", "semantic"}
        if v not in allowed:
            raise ValueError(f"chunking_strategy must be one of {allowed}")
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cached singleton — call this everywhere instead of Settings()."""
    return Settings()


# Module-level convenience alias
settings = get_settings()

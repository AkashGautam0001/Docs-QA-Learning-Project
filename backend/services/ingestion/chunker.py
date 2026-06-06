"""
backend/services/ingestion/chunker.py
─────────────────────────────────────────────────────────────────
Recursive hierarchical chunker with page attribution.

Splits on natural boundaries (paragraph → sentence → word),
preserving page numbers for citation generation.

Production default: recursive. Best overall quality / cost ratio.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from backend.core.config import settings
from backend.services.ingestion.loader import PageContent

_SEPARATORS = ["\n\n", "\n", ". ", "! ", "? ", "; ", ", ", " ", ""]


@dataclass
class Chunk:
    """Value object flowing through the pipeline."""
    text:        str
    page:        int
    chunk_index: int
    token_count: int = 0
    metadata:    dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.text.strip():
            raise ValueError("Chunk text cannot be empty")


def _word_count(text: str) -> int:
    return len(text.split())


def _make_token_counter():
    """Return a token-counting function. Falls back to word count if tiktoken unavailable."""
    try:
        import tiktoken
        enc = tiktoken.get_encoding("cl100k_base")
        return lambda t: len(enc.encode(t))
    except Exception:
        return _word_count


class RecursiveChunker:
    """
    Production recursive chunker.

    Tries separators in order: paragraph → line → sentence → word.
    Recurses until every piece fits within chunk_size tokens.
    Preserves page number attribution for citations.
    """

    def __init__(
        self,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
        separators: list[str] | None = None,
    ):
        self.chunk_size    = chunk_size    or settings.chunk_size
        self.chunk_overlap = chunk_overlap or settings.chunk_overlap
        self.separators    = separators    or _SEPARATORS
        self._token_len    = _make_token_counter()

        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be < chunk_size")

    def chunk_pages(self, pages: list[PageContent], doc_id: str) -> list[Chunk]:
        """
        Chunk all pages from a document.
        Each chunk retains the page number it came from.
        """
        all_chunks: list[Chunk] = []
        global_idx = 0

        for page in pages:
            raw = self._split_text(page.text, self.separators)
            for text in raw:
                if not text.strip():
                    continue
                all_chunks.append(
                    Chunk(
                        text=text.strip(),
                        page=page.page_number,
                        chunk_index=global_idx,
                        token_count=self._token_len(text),
                        metadata={
                            "doc_id":   doc_id,
                            "page":     page.page_number,
                            "strategy": "recursive",
                            "chunk_size":    self.chunk_size,
                            "chunk_overlap": self.chunk_overlap,
                        },
                    )
                )
                global_idx += 1

        return all_chunks

    # ── internal split logic ──────────────────────────────────

    def _split_text(self, text: str, separators: list[str]) -> list[str]:
        if not text.strip():
            return []
        if self._token_len(text) <= self.chunk_size:
            return [text.strip()]

        for i, sep in enumerate(separators):
            if sep == "":
                parts = list(text)
            elif sep in text:
                parts = text.split(sep)
                parts = [
                    (p + sep if j < len(parts) - 1 else p)
                    for j, p in enumerate(parts)
                ]
            else:
                continue

            remaining = separators[i + 1:] if i + 1 < len(separators) else [""]
            return self._merge(parts, remaining)

        return [text[i : i + self.chunk_size] for i in range(0, len(text), self.chunk_size)]

    def _merge(self, parts: list[str], remaining: list[str]) -> list[str]:
        results: list[str] = []
        current = ""

        for part in parts:
            part = part.strip()
            if not part:
                continue

            tentative = (current + " " + part).strip() if current else part

            if self._token_len(tentative) <= self.chunk_size:
                current = tentative
            else:
                if current:
                    results.append(current)
                    words = current.split()
                    current = " ".join(words[-self.chunk_overlap:]) if words else ""

                if self._token_len(part) > self.chunk_size:
                    results.extend(self._split_text(part, remaining))
                    current = ""
                else:
                    current = (current + " " + part).strip() if current else part

        if current.strip():
            results.append(current.strip())

        return [r for r in results if r.strip()]

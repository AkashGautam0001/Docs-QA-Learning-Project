"""
backend/services/ingestion/loader.py
─────────────────────────────────────────────────────────────────
Load raw text + page metadata from uploaded files.

Supports: PDF, TXT, MD, DOCX
Returns a list of (page_number, text) tuples so downstream
chunkers can preserve page attribution for citations.
"""
from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class PageContent:
    page_number: int   # 1-based
    text: str


class DocumentLoader:
    """
    Loads a document and returns per-page text.

    Usage
    ─────
    loader = DocumentLoader()
    pages  = loader.load_bytes(file_bytes, filename="report.pdf")
    full_text = " ".join(p.text for p in pages)
    """

    def load_bytes(self, data: bytes, filename: str) -> list[PageContent]:
        """Load from raw bytes (used with FastAPI UploadFile)."""
        suffix = Path(filename).suffix.lower()

        if suffix == ".pdf":
            return self._load_pdf(data)
        elif suffix in {".txt", ".md", ".rst"}:
            return self._load_text(data)
        elif suffix == ".docx":
            return self._load_docx(data)
        else:
            raise ValueError(
                f"Unsupported file type: {suffix!r}. "
                "Supported: .pdf, .txt, .md, .docx"
            )

    def load_file(self, path: str | Path) -> list[PageContent]:
        """Load from a file path (used in tests + scripts)."""
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"File not found: {p}")
        return self.load_bytes(p.read_bytes(), p.name)

    @property
    def supported_extensions(self) -> set[str]:
        return {".pdf", ".txt", ".md", ".rst", ".docx"}

    # ── format handlers ───────────────────────────────────────

    @staticmethod
    def _load_pdf(data: bytes) -> list[PageContent]:
        try:
            from pypdf import PdfReader
        except ImportError:
            raise ImportError("Install pypdf: pip install pypdf")

        reader = PdfReader(io.BytesIO(data))
        pages: list[PageContent] = []

        for i, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            text = text.strip()
            if text:
                pages.append(PageContent(page_number=i, text=text))

        logger.info("Loaded PDF: %d pages, %d non-empty", len(reader.pages), len(pages))
        return pages

    @staticmethod
    def _load_text(data: bytes) -> list[PageContent]:
        text = data.decode("utf-8", errors="replace").strip()
        # Treat every ~500 words as a "page" for citation granularity
        words = text.split()
        page_size = 500
        pages = []
        for i, start in enumerate(range(0, len(words), page_size)):
            chunk_text = " ".join(words[start : start + page_size])
            if chunk_text.strip():
                pages.append(PageContent(page_number=i + 1, text=chunk_text))
        return pages or [PageContent(page_number=1, text=text)]

    @staticmethod
    def _load_docx(data: bytes) -> list[PageContent]:
        try:
            from docx import Document
        except ImportError:
            raise ImportError("Install python-docx: pip install python-docx")

        doc = Document(io.BytesIO(data))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        full_text = "\n\n".join(paragraphs)
        return [PageContent(page_number=1, text=full_text)]

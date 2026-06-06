"""
tests/unit/test_chunker.py
─────────────────────────────────────────────────────────────────
Unit tests for the RecursiveChunker.
Run: pytest tests/unit/test_chunker.py -v
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from backend.services.ingestion.chunker import Chunk, RecursiveChunker
from backend.services.ingestion.loader import PageContent


SHORT_TEXT = "Hello world. This is a short test sentence."

MEDIUM_TEXT = """
Retrieval-Augmented Generation (RAG) combines retrieval with generation.
The system retrieves relevant documents from a vector database.
These documents are passed as context to a language model.
The language model generates a grounded answer based on the context.

This approach significantly reduces hallucination compared to standard inference.
Without retrieval, the model relies solely on its training data.
With retrieval, every claim can be traced back to a source document.
""".strip()

LONG_TEXT = (MEDIUM_TEXT + "\n\n") * 15


def make_pages(text: str) -> list[PageContent]:
    return [PageContent(page_number=1, text=text)]


class TestRecursiveChunker:

    def test_short_text_returns_one_chunk(self):
        chunker = RecursiveChunker(chunk_size=500)
        chunks = chunker.chunk_pages(make_pages(SHORT_TEXT), "doc1")
        assert len(chunks) == 1
        assert chunks[0].text.strip() == SHORT_TEXT.strip()

    def test_long_text_produces_multiple_chunks(self):
        chunker = RecursiveChunker(chunk_size=64, chunk_overlap=8)
        chunks = chunker.chunk_pages(make_pages(LONG_TEXT), "doc1")
        assert len(chunks) > 1

    def test_no_empty_chunks(self):
        chunker = RecursiveChunker(chunk_size=64, chunk_overlap=8)
        chunks = chunker.chunk_pages(make_pages(LONG_TEXT), "doc1")
        for c in chunks:
            assert c.text.strip() != ""

    def test_chunks_are_within_size_budget(self):
        size = 80
        chunker = RecursiveChunker(chunk_size=size, chunk_overlap=10)
        chunks = chunker.chunk_pages(make_pages(LONG_TEXT), "doc1")
        for c in chunks:
            # token_count may be word-count based in test env without tiktoken
            assert c.token_count <= size + 20  # generous tolerance

    def test_metadata_contains_doc_id(self):
        chunker = RecursiveChunker()
        chunks = chunker.chunk_pages(make_pages(SHORT_TEXT), "my_doc_123")
        assert chunks[0].metadata["doc_id"] == "my_doc_123"

    def test_metadata_contains_strategy(self):
        chunker = RecursiveChunker()
        chunks = chunker.chunk_pages(make_pages(SHORT_TEXT), "doc1")
        assert chunks[0].metadata["strategy"] == "recursive"

    def test_page_number_preserved(self):
        pages = [
            PageContent(page_number=3, text=MEDIUM_TEXT),
        ]
        chunker = RecursiveChunker(chunk_size=50, chunk_overlap=5)
        chunks = chunker.chunk_pages(pages, "doc1")
        for c in chunks:
            assert c.page == 3

    def test_chunk_indices_sequential(self):
        chunker = RecursiveChunker(chunk_size=50, chunk_overlap=5)
        chunks = chunker.chunk_pages(make_pages(LONG_TEXT), "doc1")
        indices = [c.chunk_index for c in chunks]
        assert indices == list(range(len(chunks)))

    def test_multi_page_document(self):
        pages = [
            PageContent(page_number=1, text=MEDIUM_TEXT),
            PageContent(page_number=2, text=MEDIUM_TEXT),
            PageContent(page_number=3, text=MEDIUM_TEXT),
        ]
        chunker = RecursiveChunker(chunk_size=60, chunk_overlap=8)
        chunks = chunker.chunk_pages(pages, "doc1")
        pages_seen = {c.page for c in chunks}
        assert pages_seen == {1, 2, 3}

    def test_overlap_must_be_less_than_size(self):
        with pytest.raises(ValueError):
            RecursiveChunker(chunk_size=50, chunk_overlap=50)

    def test_empty_pages_returns_no_chunks(self):
        chunker = RecursiveChunker()
        chunks = chunker.chunk_pages([], "doc1")
        assert chunks == []

    def test_chunk_dataclass_rejects_empty_text(self):
        with pytest.raises(ValueError):
            Chunk(text="   ", page=1, chunk_index=0)


class TestDocumentLoader:

    def test_load_text_bytes(self):
        from backend.services.ingestion.loader import DocumentLoader
        loader = DocumentLoader()
        text = "Hello world. This is a test document with some content."
        pages = loader.load_bytes(text.encode(), "test.txt")
        assert len(pages) >= 1
        assert "Hello world" in pages[0].text

    def test_unsupported_format_raises(self):
        from backend.services.ingestion.loader import DocumentLoader
        loader = DocumentLoader()
        with pytest.raises(ValueError, match="Unsupported"):
            loader.load_bytes(b"data", "file.xyz")

    def test_supported_extensions(self):
        from backend.services.ingestion.loader import DocumentLoader
        loader = DocumentLoader()
        assert ".pdf"  in loader.supported_extensions
        assert ".txt"  in loader.supported_extensions
        assert ".docx" in loader.supported_extensions

    def test_empty_text_file(self):
        from backend.services.ingestion.loader import DocumentLoader
        loader = DocumentLoader()
        pages = loader.load_bytes(b"   ", "empty.txt")
        # empty text may produce 0 or 1 empty page — we just check no crash
        assert isinstance(pages, list)


class TestCostComputation:

    def test_zero_tokens_zero_cost(self):
        from backend.utils.cost_tracker import compute_cost
        assert compute_cost(0, 0) == 0.0

    def test_gpt4o_mini_typical_request(self):
        from backend.utils.cost_tracker import compute_cost
        # 1000 prompt + 200 completion at default rates
        cost = compute_cost(1000, 200)
        # 1000/1M * 0.15 + 200/1M * 0.60 = 0.00015 + 0.00012 = 0.00027
        assert abs(cost - 0.00027) < 1e-7

    def test_large_request_cost(self):
        from backend.utils.cost_tracker import compute_cost
        cost = compute_cost(10_000, 1_000)
        assert cost > 0.001

    def test_only_prompt_tokens(self):
        from backend.utils.cost_tracker import compute_cost
        cost = compute_cost(1_000_000, 0)
        assert abs(cost - 0.15) < 0.001


class TestSchemas:

    def test_query_request_requires_question(self):
        from backend.models.schemas import QueryRequest
        with pytest.raises(Exception):
            QueryRequest(question="")

    def test_query_request_valid(self):
        from backend.models.schemas import QueryRequest
        req = QueryRequest(question="What is RAG?")
        assert req.question == "What is RAG?"

    def test_document_status_enum(self):
        from backend.models.schemas import DocumentStatus
        assert DocumentStatus.ready.value == "ready"
        assert DocumentStatus.failed.value == "failed"

    def test_chunk_metadata_type(self):
        from backend.services.ingestion.chunker import Chunk
        c = Chunk(text="Hello world test", page=2, chunk_index=5, token_count=3)
        assert c.page == 2
        assert c.chunk_index == 5
        assert c.metadata == {}

    def test_sse_event_types(self):
        from backend.models.schemas import SSEEvent, SSEEventType
        e = SSEEvent(type=SSEEventType.delta, data={"content": "hello"})
        d = e.model_dump()
        assert d["type"] == "delta"
        assert d["data"]["content"] == "hello"

    def test_ingestion_result_fields(self):
        from backend.models.schemas import IngestionResult
        r = IngestionResult(
            doc_id="abc", filename="test.pdf",
            chunks=42, pages=10,
            strategy="recursive", elapsed_secs=1.5, tokens_used=500,
        )
        assert r.chunks == 42
        assert r.pages == 10


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

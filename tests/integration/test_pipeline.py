"""
tests/integration/test_pipeline.py
─────────────────────────────────────────────────────────────────
Integration tests for the FastAPI application.
Uses httpx.AsyncClient with TestClient for in-process testing.

Run:
  pytest tests/integration/ -v
  pytest tests/integration/ -v -k "not openai"   # skip API-call tests
"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent))


@pytest.fixture
def sample_txt_bytes() -> bytes:
    return b"""
Introduction to Machine Learning

Machine learning is a subset of artificial intelligence that enables computers
to learn from data without being explicitly programmed.

Supervised Learning

In supervised learning, the algorithm learns from labeled training data.
Examples include classification and regression tasks.

Unsupervised Learning

In unsupervised learning, the algorithm finds patterns in unlabeled data.
Clustering and dimensionality reduction are common techniques.

Deep Learning

Deep learning uses neural networks with many layers to learn complex patterns.
It has achieved remarkable results in image recognition, NLP, and more.
""".strip()


@pytest.fixture
def sample_pdf_bytes() -> bytes:
    """Create a minimal valid in-memory PDF."""
    try:
        from fpdf import FPDF
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", size=12)
        pdf.cell(200, 10, txt="Test PDF for Document Q&A", ln=True)
        pdf.cell(200, 10, txt="This document is about artificial intelligence.", ln=True)
        return pdf.output(dest="S").encode("latin-1")
    except ImportError:
        # Return a stub if fpdf not available
        return b"PDF stub - fpdf not installed"


class TestChunkerIntegration:
    """Tests that don't need external APIs."""

    def test_chunker_with_real_text(self, sample_txt_bytes):
        from backend.services.ingestion.chunker import RecursiveChunker
        from backend.services.ingestion.loader import DocumentLoader

        loader  = DocumentLoader()
        pages   = loader.load_bytes(sample_txt_bytes, "test.txt")
        chunker = RecursiveChunker(chunk_size=100, chunk_overlap=10)
        chunks  = chunker.chunk_pages(pages, "test_doc")

        assert len(chunks) >= 1
        assert all(c.metadata.get("doc_id") == "test_doc" for c in chunks)
        assert all(c.text.strip() for c in chunks)

    def test_chunker_preserves_all_text(self, sample_txt_bytes):
        """All words from original should appear in some chunk."""
        from backend.services.ingestion.chunker import RecursiveChunker
        from backend.services.ingestion.loader import DocumentLoader

        loader  = DocumentLoader()
        pages   = loader.load_bytes(sample_txt_bytes, "test.txt")
        chunker = RecursiveChunker(chunk_size=80, chunk_overlap=10)
        chunks  = chunker.chunk_pages(pages, "doc")

        all_chunk_text = " ".join(c.text for c in chunks).lower()
        assert "machine learning" in all_chunk_text
        assert "supervised" in all_chunk_text
        assert "deep learning" in all_chunk_text

    def test_loader_txt(self, sample_txt_bytes):
        from backend.services.ingestion.loader import DocumentLoader
        loader = DocumentLoader()
        pages  = loader.load_bytes(sample_txt_bytes, "ml.txt")
        assert len(pages) >= 1
        full = " ".join(p.text for p in pages)
        assert "machine learning" in full.lower()


class TestVectorStoreIntegration:
    """Tests using a real in-memory ChromaDB (no external API needed)."""

    @pytest.fixture
    def tmp_store(self, tmp_path):
        from backend.services.ingestion.vector_store import VectorStore
        store = VectorStore(
            persist_dir=str(tmp_path / "chroma"),
            collection_name="test_collection",
        )
        return store

    def test_upsert_and_search(self, tmp_store):
        from backend.services.ingestion.chunker import Chunk

        # Create fake embeddings (1536-dim)
        import random
        import numpy as np
        dim = 64  # small for test speed

        chunks = [
            Chunk(text="Machine learning is great", page=1, chunk_index=0,
                  token_count=5, metadata={"doc_id": "d1", "strategy": "recursive"}),
            Chunk(text="Deep learning uses neural networks", page=1, chunk_index=1,
                  token_count=5, metadata={"doc_id": "d1", "strategy": "recursive"}),
        ]

        # Generate normalised fake embeddings
        def rand_vec():
            v = np.random.rand(dim).astype(np.float32)
            return (v / np.linalg.norm(v)).tolist()

        embeddings = [rand_vec(), rand_vec()]

        n = tmp_store.upsert_chunks(chunks, embeddings, "d1", "test.txt")
        assert n == 2
        assert tmp_store.total_chunks() == 2

    def test_delete_document(self, tmp_store):
        from backend.services.ingestion.chunker import Chunk
        import numpy as np

        def rand_vec(dim=64):
            v = np.random.rand(dim).astype(np.float32)
            return (v / np.linalg.norm(v)).tolist()

        chunks = [Chunk(text="hello", page=1, chunk_index=0, token_count=1,
                        metadata={"doc_id": "del_doc", "strategy": "recursive"})]
        tmp_store.upsert_chunks(chunks, [rand_vec()], "del_doc", "del.txt")
        assert tmp_store.total_chunks() == 1

        deleted = tmp_store.delete_document("del_doc")
        assert deleted == 1
        assert tmp_store.total_chunks() == 0

    def test_list_documents(self, tmp_store):
        from backend.services.ingestion.chunker import Chunk
        import numpy as np

        def rand_vec(dim=64):
            v = np.random.rand(dim).astype(np.float32)
            return (v / np.linalg.norm(v)).tolist()

        for i in range(3):
            chunks = [Chunk(text=f"doc {i} content", page=1, chunk_index=0,
                            token_count=3,
                            metadata={"doc_id": f"doc{i}", "strategy": "recursive"})]
            tmp_store.upsert_chunks(chunks, [rand_vec()], f"doc{i}", f"doc{i}.txt")

        docs = tmp_store.list_documents()
        assert len(docs) == 3
        doc_ids = {d["doc_id"] for d in docs}
        assert "doc0" in doc_ids

    def test_health_check(self, tmp_store):
        assert tmp_store.health_check() is True


class TestFastAPIRoutes:
    """Test FastAPI route handling with mocked services."""

    @pytest.fixture
    def client(self):
        from fastapi.testclient import TestClient
        from backend.main import app
        return TestClient(app)

    def test_root_returns_200(self, client):
        resp = client.get("/")
        assert resp.status_code == 200
        assert "name" in resp.json()

    def test_docs_returns_200(self, client):
        resp = client.get("/docs")
        assert resp.status_code == 200

    def test_list_documents_returns_list(self, client):
        # Mock the document store
        with patch("backend.api.routers.documents.get_document_store") as mock:
            mock_store = AsyncMock()
            mock_store.list_all = AsyncMock(return_value=[])
            mock.return_value = mock_store
            resp = client.get("/documents")
            assert resp.status_code == 200

    def test_upload_validates_file_size(self, client):
        # Create a file exceeding the size limit
        import io
        from backend.core.config import settings
        big_file = b"x" * (settings.max_upload_size_mb * 1024 * 1024 + 1)
        resp = client.post(
            "/documents/upload",
            files={"file": ("big.txt", io.BytesIO(big_file), "text/plain")},
        )
        assert resp.status_code == 413

    def test_query_rejects_empty_question(self, client):
        resp = client.post("/query/sync", json={"question": ""})
        assert resp.status_code == 422

    def test_health_endpoint_exists(self, client):
        # Will be degraded since Redis/OpenAI aren't running, but 200
        resp = client.get("/admin/health")
        assert resp.status_code == 200
        data = resp.json()
        assert "status" in data
        assert "redis"  in data


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

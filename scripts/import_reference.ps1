#!/usr/bin/env pwsh
# Import Pattern Update Helper
# This script shows common import replacements needed after file reorganization

Write-Host "=" * 70
Write-Host "Import Pattern Reference - After File Reorganization" -ForegroundColor Green
Write-Host "=" * 70
Write-Host ""

$patterns = @(
    @{
        Old = "from chunker import chunk_text"
        New = "from src.docs_qa.core.chunker import chunk_text"
        Module = "chunker → src/docs_qa/core/"
    },
    @{
        Old = "from embedder import embed_documents"
        New = "from src.docs_qa.core.embedder import embed_documents"
        Module = "embedder → src/docs_qa/core/"
    },
    @{
        Old = "from pipeline import run_pipeline"
        New = "from src.docs_qa.core.pipeline import run_pipeline"
        Module = "pipeline → src/docs_qa/core/"
    },
    @{
        Old = "from document_store import DocumentStore"
        New = "from src.docs_qa.data.document_store import DocumentStore"
        Module = "document_store → src/docs_qa/data/"
    },
    @{
        Old = "from vector_store import VectorStore"
        New = "from src.docs_qa.data.vector_store import VectorStore"
        Module = "vector_store → src/docs_qa/data/"
    },
    @{
        Old = "from loader import load_documents"
        New = "from src.docs_qa.data.loader import load_documents"
        Module = "loader → src/docs_qa/data/"
    },
    @{
        Old = "from schemas import Document"
        New = "from src.docs_qa.models.schemas import Document"
        Module = "schemas → src/docs_qa/models/"
    },
    @{
        Old = "from documents import *"
        New = "from src.docs_qa.models.documents import *"
        Module = "documents → src/docs_qa/models/"
    },
    @{
        Old = "from config import settings"
        New = "from src.docs_qa.config.settings import settings"
        Module = "config → src/docs_qa/config/ (renamed to settings)"
    },
    @{
        Old = "from logging import setup_logging"
        New = "from src.docs_qa.config.logging import setup_logging"
        Module = "logging → src/docs_qa/config/"
    },
    @{
        Old = "from dependencies import get_db"
        New = "from src.docs_qa.utils.dependencies import get_db"
        Module = "dependencies → src/docs_qa/utils/"
    },
    @{
        Old = "from cost_tracker import track_cost"
        New = "from src.docs_qa.utils.cost_tracker import track_cost"
        Module = "cost_tracker → src/docs_qa/utils/"
    },
    @{
        Old = "from semantic_cache import Cache"
        New = "from src.docs_qa.utils.semantic_cache import Cache"
        Module = "semantic_cache → src/docs_qa/utils/"
    },
)

foreach ($pattern in $patterns) {
    Write-Host $pattern.Module -ForegroundColor Yellow
    Write-Host "  OLD: $($pattern.Old)" -ForegroundColor Red
    Write-Host "  NEW: $($pattern.New)" -ForegroundColor Green
    Write-Host ""
}

Write-Host "=" * 70
Write-Host "Search & Replace Commands for VS Code" -ForegroundColor Cyan
Write-Host "=" * 70
Write-Host ""
Write-Host "Use Ctrl+H to open Find & Replace, then:"
Write-Host ""

$searchPatterns = @(
    @{
        Find    = "^from chunker import"
        Replace = "from src.docs_qa.core.chunker import"
        Regex   = $true
    },
    @{
        Find    = "^from embedder import"
        Replace = "from src.docs_qa.core.embedder import"
        Regex   = $true
    },
    @{
        Find    = "^from pipeline import"
        Replace = "from src.docs_qa.core.pipeline import"
        Regex   = $true
    },
    @{
        Find    = "^from document_store import"
        Replace = "from src.docs_qa.data.document_store import"
        Regex   = $true
    },
    @{
        Find    = "^from vector_store import"
        Replace = "from src.docs_qa.data.vector_store import"
        Regex   = $true
    },
    @{
        Find    = "^from loader import"
        Replace = "from src.docs_qa.data.loader import"
        Regex   = $true
    },
    @{
        Find    = "^from schemas import"
        Replace = "from src.docs_qa.models.schemas import"
        Regex   = $true
    },
    @{
        Find    = "^from documents import"
        Replace = "from src.docs_qa.models.documents import"
        Regex   = $true
    },
    @{
        Find    = "^from config import"
        Replace = "from src.docs_qa.config.settings import"
        Regex   = $true
    },
    @{
        Find    = "^from dependencies import"
        Replace = "from src.docs_qa.utils.dependencies import"
        Regex   = $true
    },
    @{
        Find    = "^from cost_tracker import"
        Replace = "from src.docs_qa.utils.cost_tracker import"
        Regex   = $true
    },
    @{
        Find    = "^from semantic_cache import"
        Replace = "from src.docs_qa.utils.semantic_cache import"
        Regex   = $true
    },
)

$i = 1
foreach ($pattern in $searchPatterns) {
    Write-Host "$i. Find (regex): $($pattern.Find)" -ForegroundColor Yellow
    Write-Host "   Replace: $($pattern.Replace)" -ForegroundColor Green
    Write-Host ""
    $i++
}

Write-Host "=" * 70
Write-Host "Notes:" -ForegroundColor Cyan
Write-Host "=" * 70
Write-Host ""
Write-Host "✓ Enable 'Use Regular Expression' (.*) in Find & Replace dialog"
Write-Host "✓ Use Ctrl+Shift+L to replace in all matching files"
Write-Host "✓ After replacement, run: python -c \"import src; print('OK')\" to verify"
Write-Host "✓ Or run tests: pytest tests/ -v"
Write-Host ""

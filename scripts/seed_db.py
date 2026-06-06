"""
scripts/seed_db.py
─────────────────────────────────────────────────────────────────
Seed the system with sample documents for testing.

Creates a sample ML/AI overview document and ingests it.
Useful for smoke-testing a fresh deployment.

Usage:
  python -m scripts.seed_db
  python -m scripts.seed_db --api-url https://your-app.railway.app
"""
from __future__ import annotations

import argparse
import io
import os
import time

import requests
from rich.console import Console

console = Console()

SAMPLE_DOC = """
Introduction to Artificial Intelligence and Machine Learning

Artificial intelligence (AI) is the simulation of human intelligence processes
by computer systems. Machine learning is a subset of AI that enables computers
to learn from data without being explicitly programmed.

Key Concepts in Machine Learning

Supervised learning algorithms learn from labeled training data. Given input-output
pairs, the model learns to map inputs to outputs. Common applications include
email spam detection, image classification, and price prediction.

Unsupervised learning discovers hidden patterns in data without labeled examples.
Clustering algorithms group similar data points together. Dimensionality reduction
techniques compress high-dimensional data into lower dimensions.

Reinforcement learning trains agents to make decisions by rewarding desired
behaviors and penalizing undesired ones. It has achieved superhuman performance
in games like Chess, Go, and various video games.

Deep Learning and Neural Networks

Deep learning uses artificial neural networks with multiple layers to learn
hierarchical representations of data. Convolutional neural networks excel at
image processing tasks. Recurrent neural networks handle sequential data like
text and time series.

Transformer architecture, introduced in the paper "Attention Is All You Need",
revolutionized natural language processing. Models like BERT and GPT are based
on transformers and have achieved state-of-the-art results across many NLP tasks.

Large Language Models

Large language models (LLMs) are trained on massive text datasets and can
generate coherent text, answer questions, summarize documents, translate
languages, and perform many other tasks. GPT-4, Claude, and Gemini are examples
of state-of-the-art large language models as of 2024.

Retrieval-Augmented Generation (RAG)

RAG combines retrieval systems with language model generation. Instead of relying
solely on training data, RAG systems retrieve relevant documents at query time
and use them as context for the language model. This approach reduces hallucination,
improves factual accuracy, and allows models to cite specific sources.

The RAG pipeline typically involves: document ingestion (loading and chunking
documents), embedding (converting text to vector representations), vector search
(finding relevant chunks), context assembly, and finally language model generation.

Evaluation Metrics

Common metrics for evaluating AI systems include accuracy, precision, recall,
and F1 score for classification tasks. For language models, BLEU, ROUGE, and
RAGAS (Retrieval Augmented Generation Assessment) are commonly used. RAGAS
specifically measures faithfulness, answer relevancy, context precision,
and context recall for RAG systems.
""".strip()


def seed(api_url: str) -> None:
    console.print(f"\n[bold cyan]Document Q&A — Seed Script[/bold cyan]")
    console.print(f"API: {api_url}\n")

    # Health check
    try:
        health = requests.get(f"{api_url}/admin/health", timeout=10).json()
        status = health.get("status", "unknown")
        console.print(f"Health: [{'green' if status == 'ok' else 'yellow'}]{status}[/]")
    except Exception as e:
        console.print(f"[red]Cannot reach API: {e}[/red]")
        return

    # Upload sample document
    console.print("\n[yellow]Uploading sample document...[/yellow]")
    file_bytes = SAMPLE_DOC.encode("utf-8")

    resp = requests.post(
        f"{api_url}/documents/upload",
        files={"file": ("ai_ml_overview.txt", io.BytesIO(file_bytes), "text/plain")},
        timeout=30,
    )

    if not resp.ok:
        console.print(f"[red]Upload failed: {resp.status_code} — {resp.text}[/red]")
        return

    record = resp.json()
    doc_id = record["doc_id"]
    console.print(f"[green]Uploaded! doc_id={doc_id}[/green]")

    # Poll for ready
    console.print("Waiting for indexing...")
    for _ in range(30):
        time.sleep(2)
        doc = requests.get(f"{api_url}/documents/{doc_id}", timeout=5).json()
        status = doc.get("status")
        console.print(f"  Status: {status}")
        if status == "ready":
            console.print(f"[green]✅ Indexed! {doc.get('chunk_count')} chunks[/green]")
            break
        if status == "failed":
            console.print("[red]❌ Ingestion failed[/red]")
            return
    else:
        console.print("[yellow]⏳ Still processing... check status manually[/yellow]")
        return

    # Test a query
    console.print("\n[yellow]Running test query...[/yellow]")
    resp = requests.post(
        f"{api_url}/query/sync",
        json={"question": "What is Retrieval-Augmented Generation?", "doc_ids": [doc_id]},
        timeout=30,
    )

    if resp.ok:
        result = resp.json()
        console.print(f"\n[bold]Test Query:[/bold] What is Retrieval-Augmented Generation?")
        console.print(f"[bold]Answer:[/bold] {result.get('answer', '')[:300]}...")
        console.print(f"[dim]Citations: {len(result.get('citations', []))} | Tokens: {result.get('tokens_used', 0)} | Cost: ${result.get('cost_usd', 0):.6f}[/dim]")
        console.print("\n[green]✅ Seed complete! System is ready.[/green]")
    else:
        console.print(f"[yellow]Query test failed: {resp.status_code}[/yellow]")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--api-url", default=os.getenv("API_URL", "http://localhost:8000"))
    args = parser.parse_args()
    seed(args.api_url)

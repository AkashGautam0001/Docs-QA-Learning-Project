"""
frontend/utils/api_client.py
─────────────────────────────────────────────────────────────────
HTTP client for the FastAPI backend.

Handles:
  - Base URL configuration (env var or default localhost)
  - JSON requests with timeout + error handling
  - SSE streaming (yields parsed event dicts)
  - File upload (multipart form)
"""
from __future__ import annotations

import json
import os
from typing import Any, Generator

import requests
from requests.exceptions import ConnectionError, Timeout

API_BASE = os.getenv("API_URL", "http://localhost:8000")
TIMEOUT  = 30


class APIError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"API error {status_code}: {detail}")


def _handle_response(resp: requests.Response) -> dict:
    if not resp.ok:
        try:
            detail = resp.json().get("detail", resp.text)
        except Exception:
            detail = resp.text
        raise APIError(resp.status_code, detail)
    return resp.json()


# ── Documents ─────────────────────────────────────────────────────

def upload_document(file_bytes: bytes, filename: str) -> dict:
    """Upload a document. Returns DocumentRecord dict."""
    try:
        resp = requests.post(
            f"{API_BASE}/documents/upload",
            files={"file": (filename, file_bytes, "application/octet-stream")},
            timeout=TIMEOUT,
        )
        return _handle_response(resp)
    except ConnectionError:
        raise APIError(503, f"Cannot connect to API at {API_BASE}. Is the backend running?")
    except Timeout:
        raise APIError(
            504,
            "The upload request timed out. Check the document library before retrying.",
        )


def list_documents() -> list[dict]:
    try:
        resp = requests.get(f"{API_BASE}/documents", timeout=TIMEOUT)
        return _handle_response(resp) or []
    except (ConnectionError, Timeout):
        return []


def get_document(doc_id: str) -> dict | None:
    try:
        resp = requests.get(f"{API_BASE}/documents/{doc_id}", timeout=TIMEOUT)
        if resp.status_code == 404:
            return None
        return _handle_response(resp)
    except (ConnectionError, Timeout):
        return None


def delete_document(doc_id: str) -> bool:
    try:
        resp = requests.delete(f"{API_BASE}/documents/{doc_id}", timeout=TIMEOUT)
        return resp.status_code == 204
    except (ConnectionError, Timeout):
        return False


# ── Query (SSE streaming) ─────────────────────────────────────────

def stream_query(
    question: str,
    doc_ids: list[str] | None = None,
    session_id: str | None = None,
) -> Generator[dict, None, None]:
    """
    Stream a RAG query. Yields parsed SSE event dicts.

    Event types: citation, delta, metadata, cost, error, done
    """
    payload: dict[str, Any] = {"question": question}
    if doc_ids:
        payload["doc_ids"] = doc_ids
    if session_id:
        payload["session_id"] = session_id

    try:
        with requests.post(
            f"{API_BASE}/query",
            json=payload,
            stream=True,
            timeout=60,
            headers={"Accept": "text/event-stream"},
        ) as resp:
            if not resp.ok:
                yield {"type": "error", "data": {"message": f"API error {resp.status_code}"}}
                return

            buffer = ""
            for raw_chunk in resp.iter_content(chunk_size=None, decode_unicode=True):
                if not raw_chunk:
                    continue
                buffer += raw_chunk
                lines = buffer.split("\n")
                buffer = lines.pop()

                for line in lines:
                    line = line.strip()
                    if not line.startswith("data: "):
                        continue
                    raw = line[6:].strip()
                    if not raw:
                        continue
                    try:
                        event = json.loads(raw)
                        yield event
                    except json.JSONDecodeError:
                        continue

    except ConnectionError:
        yield {"type": "error", "data": {"message": f"Cannot connect to API at {API_BASE}"}}
    except Timeout:
        yield {"type": "error", "data": {"message": "Request timed out"}}


# ── Evaluation ────────────────────────────────────────────────────

def run_evaluation(questions: list[dict]) -> dict:
    try:
        resp = requests.post(
            f"{API_BASE}/eval/run",
            json=questions,
            timeout=300,  # eval can take a while
        )
        return _handle_response(resp)
    except ConnectionError:
        raise APIError(503, f"Cannot connect to API at {API_BASE}")


def get_eval_results() -> dict | None:
    try:
        resp = requests.get(f"{API_BASE}/eval/results", timeout=TIMEOUT)
        if resp.status_code == 404:
            return None
        return _handle_response(resp)
    except ConnectionError:
        return None


# ── Admin ─────────────────────────────────────────────────────────

def health_check() -> dict:
    try:
        resp = requests.get(f"{API_BASE}/admin/health", timeout=5)
        return _handle_response(resp)
    except (ConnectionError, Timeout):
        return {"status": "degraded", "redis": False, "chroma": False, "openai": False}


def get_stats() -> dict:
    try:
        resp = requests.get(f"{API_BASE}/admin/stats", timeout=TIMEOUT)
        return _handle_response(resp)
    except ConnectionError:
        return {}


def get_cache_stats() -> dict:
    try:
        resp = requests.get(f"{API_BASE}/admin/cache/stats", timeout=TIMEOUT)
        return _handle_response(resp)
    except ConnectionError:
        return {}


def clear_cache() -> dict:
    try:
        resp = requests.delete(f"{API_BASE}/admin/cache", timeout=TIMEOUT)
        return _handle_response(resp)
    except ConnectionError:
        raise APIError(503, "Cannot connect to API")

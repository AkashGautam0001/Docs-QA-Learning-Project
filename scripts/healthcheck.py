"""
scripts/healthcheck.py
─────────────────────────────────────────────────────────────────
Standalone healthcheck — used by Docker HEALTHCHECK and CI.

Exit codes:
  0 — healthy (or degraded in non-strict mode)
  1 — unreachable / all-down (or any component down in strict mode)

Usage:
  python scripts/healthcheck.py
  python scripts/healthcheck.py --url https://myapp.railway.app
  python scripts/healthcheck.py --strict    # exit 1 if any component down
"""
from __future__ import annotations

import argparse
import os
import sys

import requests

DEFAULT_URL = os.getenv("API_URL", "http://localhost:8000")


def check(api_url: str, strict: bool = False) -> int:
    try:
        resp    = requests.get(f"{api_url}/admin/health", timeout=10)
        health  = resp.json()
    except Exception as exc:
        print(f"CRITICAL: cannot reach {api_url} — {exc}", file=sys.stderr)
        return 1

    status = health.get("status", "unknown")
    redis  = health.get("redis",  False)
    chroma = health.get("chroma", False)
    openai = health.get("openai", False)

    ok_str  = lambda b: "ok"   if b else "FAIL"
    print(
        f"status={status}  "
        f"redis={ok_str(redis)}  "
        f"chroma={ok_str(chroma)}  "
        f"openai={ok_str(openai)}"
    )

    if strict:
        return 0 if status == "ok" else 1
    return 0 if resp.status_code < 500 else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Healthcheck for Document Q&A API")
    parser.add_argument("--url",    default=DEFAULT_URL, help="API base URL")
    parser.add_argument("--strict", action="store_true",
                        help="Exit 1 if any component is degraded")
    args = parser.parse_args()
    sys.exit(check(args.url, args.strict))

"""
scripts/run_eval.py
─────────────────────────────────────────────────────────────────
CLI script to run the RAGAS evaluation suite.

Usage:
  # Against running API
  python -m scripts.run_eval

  # Custom questions file + output
  python -m scripts.run_eval \\
    --questions tests/eval/questions.json \\
    --api-url http://localhost:8000 \\
    --output results/eval_run.json

  # Docker
  docker compose run --rm backend python -m scripts.run_eval
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import requests
from rich.console import Console
from rich.table import Table

console = Console()


def run_eval(
    questions_file: str,
    api_url: str,
    output_file: str | None,
) -> None:
    questions_path = Path(questions_file)
    if not questions_path.exists():
        console.print(f"[red]Questions file not found: {questions_path}[/red]")
        sys.exit(1)

    with open(questions_path) as f:
        questions = json.load(f)

    console.print(f"\n[bold cyan]Document Q&A — RAGAS Evaluation[/bold cyan]")
    console.print(f"Questions : {len(questions)}")
    console.print(f"API       : {api_url}")
    console.print()

    # Check API health first
    try:
        health = requests.get(f"{api_url}/admin/health", timeout=5).json()
        if health.get("status") != "ok":
            console.print(f"[yellow]⚠️  API is degraded: {health}[/yellow]")
        else:
            console.print("[green]✅ API health: ok[/green]")
    except Exception as e:
        console.print(f"[red]❌ Cannot reach API at {api_url}: {e}[/red]")
        sys.exit(1)

    # Run evaluation
    console.print(f"\n[yellow]Running {len(questions)} questions through RAGAS...[/yellow]")
    console.print("[dim](This may take 2–10 minutes depending on question count)[/dim]\n")

    try:
        resp = requests.post(
            f"{api_url}/eval/run",
            json=questions,
            timeout=600,
        )
        if not resp.ok:
            console.print(f"[red]Eval failed: {resp.status_code} — {resp.text}[/red]")
            sys.exit(1)

        report = resp.json()

    except requests.Timeout:
        console.print("[red]Evaluation timed out after 10 minutes.[/red]")
        sys.exit(1)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)

    # Display results
    metrics = report.get("metrics", {})

    table = Table(title=f"RAGAS Evaluation Results — Run {report.get('run_id', '?')}")
    table.add_column("Metric",           style="cyan",  width=25)
    table.add_column("Score",            style="bold",  justify="right", width=10)
    table.add_column("Grade",            width=8)
    table.add_column("Interpretation",  width=40)

    metric_info = [
        ("faithfulness",      "Hallucination resistance — higher is better"),
        ("answer_relevancy",  "Answer stays on-topic — higher is better"),
        ("context_precision", "Retrieval signal/noise — higher is better"),
        ("context_recall",    "Retrieval coverage — higher is better"),
    ]

    for key, interp in metric_info:
        val = metrics.get(key, 0.0)
        if val >= 0.80:
            grade, color = "🟢 A", "green"
        elif val >= 0.65:
            grade, color = "🟡 B", "yellow"
        elif val >= 0.50:
            grade, color = "🟠 C", "orange3"
        else:
            grade, color = "🔴 D", "red"

        table.add_row(
            key.replace("_", " ").title(),
            f"[{color}]{val:.4f}[/{color}]",
            grade,
            interp,
        )

    console.print(table)
    console.print(f"\n[dim]Questions evaluated: {report.get('num_questions', '?')}[/dim]")
    console.print(f"[dim]Timestamp: {report.get('timestamp', '')[:19]}[/dim]")

    # Save output
    if output_file:
        out_path = Path(output_file)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w") as f:
            json.dump(report, f, indent=2)
        console.print(f"\n[green]Results saved to: {out_path}[/green]")
    else:
        # Default: save to results/
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out = Path(f"results/eval_{ts}.json")
        out.parent.mkdir(exist_ok=True)
        with open(out, "w") as f:
            json.dump(report, f, indent=2)
        console.print(f"\n[green]Results saved to: {out}[/green]")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run RAGAS evaluation suite")
    parser.add_argument(
        "--questions",
        default="tests/eval/questions.json",
        help="Path to questions JSON file",
    )
    parser.add_argument(
        "--api-url",
        default=os.getenv("API_URL", "http://localhost:8000"),
        help="Backend API base URL",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output JSON file path (default: results/eval_TIMESTAMP.json)",
    )
    args = parser.parse_args()
    run_eval(args.questions, args.api_url, args.output)

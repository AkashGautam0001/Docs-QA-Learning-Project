"""
backend/services/evaluation/ragas_eval.py
─────────────────────────────────────────────────────────────────
RAGAS evaluation harness.

Runs a 50-question test suite against the live RAG pipeline
and produces faithfulness / relevancy / precision / recall scores.

Usage
─────
evaluator = RAGASEvaluator(pipeline)
report    = await evaluator.run(questions)
print(report.metrics)
"""
from __future__ import annotations

import logging
from typing import Any

from backend.core.logging import get_logger
from backend.models.schemas import EvalMetrics, EvalQuestion, EvalReport

logger = get_logger(__name__)


class RAGASEvaluator:
    """
    Wraps RAGAS library with async-friendly interface.

    Parameters
    ----------
    pipeline : RetrievalPipeline — used to generate answers
    """

    def __init__(self, pipeline):
        self._pipeline = pipeline

    async def run(
        self,
        questions: list[EvalQuestion],
        metrics: list[str] | None = None,
    ) -> EvalReport:
        """
        Run RAGAS evaluation on all questions.

        Each question:
          1. Runs through our RAG pipeline to get answer + context
          2. RAGAS compares against ground_truth using LLM-as-judge

        Returns EvalReport with aggregate scores + per-question breakdown.
        """
        try:
            # ragas 0.4.x imports ChatVertexAI from langchain_community at module load
            # time, but langchain-community 0.4+ removed that path. Patch it before
            # ragas loads so the import succeeds (we never actually use Vertex AI).
            import sys
            from types import ModuleType
            _vc_path = "langchain_community.chat_models.vertexai"
            if _vc_path not in sys.modules:
                _fake = ModuleType(_vc_path)
                _fake.ChatVertexAI = type("ChatVertexAI", (), {})  # type: ignore[attr-defined]
                sys.modules[_vc_path] = _fake

            from ragas import evaluate as ragas_evaluate
            from ragas.metrics import (
                faithfulness,
                answer_relevancy,
                context_precision,
                context_recall,
            )
            from datasets import Dataset
        except ImportError as exc:
            raise ImportError("pip install ragas datasets") from exc

        logger.info("eval_start", n_questions=len(questions))

        # 1. Run pipeline on every question to get answers + contexts
        rows = await self._collect_pipeline_outputs(questions)

        # 2. Build HuggingFace Dataset
        dataset = Dataset.from_dict({
            "question":     [r["question"]     for r in rows],
            "answer":       [r["answer"]        for r in rows],
            "contexts":     [r["contexts"]      for r in rows],
            "ground_truth": [r["ground_truth"]  for r in rows],
        })

        # 3. Select metrics
        all_metrics = [faithfulness, answer_relevancy, context_precision, context_recall]
        if metrics:
            metric_map = {
                "faithfulness":      faithfulness,
                "answer_relevancy":  answer_relevancy,
                "context_precision": context_precision,
                "context_recall":    context_recall,
            }
            selected = [metric_map[m] for m in metrics if m in metric_map]
        else:
            selected = all_metrics

        # 4. Run RAGAS
        logger.info("running_ragas_evaluation")
        result = ragas_evaluate(dataset=dataset, metrics=selected)
        df = result.to_pandas()

        score_cols = [c for c in df.columns if c not in {"question","answer","contexts","ground_truth"}]
        agg = {col: float(df[col].mean()) for col in score_cols}

        report = EvalReport(
            num_questions=len(questions),
            metrics=EvalMetrics(
                faithfulness=agg.get("faithfulness", 0.0),
                answer_relevancy=agg.get("answer_relevancy", 0.0),
                context_precision=agg.get("context_precision", 0.0),
                context_recall=agg.get("context_recall", 0.0),
            ),
            per_question=df.to_dict(orient="records"),
        )

        logger.info("eval_complete", metrics=agg)
        return report

    async def _collect_pipeline_outputs(
        self, questions: list[EvalQuestion]
    ) -> list[dict[str, Any]]:
        """Run the RAG pipeline on each question and collect outputs."""
        from backend.models.schemas import QueryRequest, SSEEventType

        rows = []
        for eq in questions:
            req = QueryRequest(question=eq.question, session_id="eval")
            answer = ""
            contexts: list[str] = []

            async for event in self._pipeline.stream(req):
                if event.type == SSEEventType.delta:
                    answer += event.data.get("content", "")
                elif event.type == SSEEventType.citation:
                    excerpt = event.data.get("excerpt", "")
                    if excerpt:
                        contexts.append(excerpt)

            rows.append({
                "question":     eq.question,
                "answer":       answer or "No answer generated.",
                "contexts":     contexts or ["No context retrieved."],
                "ground_truth": eq.ground_truth,
            })

        return rows

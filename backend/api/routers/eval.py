"""
backend/api/routers/eval.py
─────────────────────────────────────────────────────────────────
Evaluation endpoints.

POST /eval/run      → run RAGAS evaluation suite
GET  /eval/results  → retrieve latest run results (cached in Redis)
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from redis.asyncio import Redis

from backend.api.dependencies import get_ragas_evaluator, get_redis
from backend.core.logging import get_logger
from backend.models.schemas import EvalQuestion, EvalReport
from backend.services.evaluation.ragas_eval import RAGASEvaluator

logger = get_logger(__name__)
router = APIRouter(prefix="/eval", tags=["evaluation"])

_RESULTS_KEY = "eval:latest_results"


@router.post(
    "/run",
    response_model=EvalReport,
    summary="Run RAGAS evaluation suite",
)
async def run_evaluation(
    questions: list[EvalQuestion],
    evaluator: RAGASEvaluator = Depends(get_ragas_evaluator),
    redis:     Redis           = Depends(get_redis),
):
    """
    Run the evaluation suite against the live RAG pipeline.
    Provide a list of {question, ground_truth} pairs.
    Results are cached in Redis for retrieval via GET /eval/results.
    """
    if len(questions) == 0:
        raise HTTPException(status_code=400, detail="Provide at least 1 question")
    if len(questions) > 100:
        raise HTTPException(status_code=400, detail="Max 100 questions per run")

    logger.info("eval_run_start", n_questions=len(questions))
    report = await evaluator.run(questions)

    # Persist results
    await redis.set(_RESULTS_KEY, report.model_dump_json(), ex=86400 * 7)
    logger.info("eval_run_complete", metrics=report.metrics.model_dump())

    return report


@router.get(
    "/results",
    response_model=EvalReport,
    summary="Retrieve latest evaluation results",
)
async def get_latest_results(redis: Redis = Depends(get_redis)):
    raw = await redis.get(_RESULTS_KEY)
    if not raw:
        raise HTTPException(status_code=404, detail="No evaluation results found. Run POST /eval/run first.")
    return EvalReport(**json.loads(raw))

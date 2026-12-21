"""RAG evaluation execution and report retrieval routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from schemas.response_schemas import EvaluateRequest
from services.evaluation_service import load_latest_evaluation, run_and_save_evaluation
from services.gemini_service import GeminiServiceError

router = APIRouter(tags=["evaluation"])


@router.post("/api/v1/evaluate")
async def evaluate_endpoint(payload: EvaluateRequest) -> dict:
    """Run the RAG evaluation suite and persist its report."""
    try:
        return run_and_save_evaluation(top_k=payload.top_k, live=payload.live)
    except GeminiServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Evaluation failed: {exc}") from exc


@router.get("/api/v1/evaluation/results")
async def evaluation_results_endpoint() -> dict:
    """Return the most recent saved RAG evaluation report."""
    report = load_latest_evaluation()
    if report is None:
        raise HTTPException(
            status_code=404,
            detail="No evaluation report found yet. Run POST /api/v1/evaluate first.",
        )
    return report

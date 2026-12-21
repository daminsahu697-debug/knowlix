"""Structured research summarization and AI insights routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from database.qdrant_client import QdrantServiceError
from schemas.response_schemas import (
    InsightRequest,
    InsightResponse,
    SummarizeRequest,
    SummarizeResponse,
)
from services.document_service import DocumentNotFoundError
from services.gemini_service import GeminiServiceError
from services.rag_service import run_ai_insight
from services.summarization_service import summarize_document

router = APIRouter(tags=["summaries"])


@router.post("/api/v1/summarize", response_model=SummarizeResponse)
async def summarize_endpoint(payload: SummarizeRequest) -> dict:
    """Generate a 9-section structured summary (map-reduce for long PDFs)."""
    try:
        return summarize_document(payload.document_id)
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except QdrantServiceError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/api/v1/insights", response_model=InsightResponse)
@router.post("/api/insights", response_model=InsightResponse, include_in_schema=False)
async def insights_endpoint(payload: InsightRequest) -> dict:
    """Generate grounded AI insights for an indexed document."""
    try:
        return run_ai_insight(
            insight_type=payload.type,
            document_id=payload.document_id,
            claim=payload.claim,
        )
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except QdrantServiceError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

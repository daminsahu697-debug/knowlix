"""Semantic search, RAG chat, document comparison, and AI insights routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from database.qdrant_client import QdrantServiceError
from schemas.api import (
    ChatRequest,
    ChatResponse,
    CompareRequest,
    CompareResponse,
    InsightRequest,
    InsightResponse,
    SearchRequest,
    SearchResponse,
)
from services.gemini_service import GeminiServiceError
from services.rag_service import (
    DocumentNotFoundError,
    run_ai_insight,
    run_document_comparison,
    run_rag_chat,
    run_semantic_search,
)

router = APIRouter(prefix="/api", tags=["research"])


@router.post("/search", response_model=SearchResponse)
async def semantic_search_endpoint(payload: SearchRequest) -> dict:
    """Run vector similarity search across embedded local Qdrant."""
    try:
        return run_semantic_search(
            payload.query,
            document_ids=payload.document_ids,
            top_k=payload.top_k,
        )
    except GeminiServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except QdrantServiceError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(payload: ChatRequest) -> dict:
    """Answer a research question grounded in retrieved Qdrant chunks."""
    try:
        return run_rag_chat(
            question=payload.question,
            document_ids=payload.document_ids,
            session_id=payload.session_id,
            top_k=payload.top_k,
        )
    except GeminiServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except QdrantServiceError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/compare", response_model=CompareResponse)
async def compare_endpoint(payload: CompareRequest) -> dict:
    """Compare two indexed papers across five structured research dimensions."""
    try:
        return run_document_comparison(
            payload.document_ids[0],
            payload.document_ids[1],
        )
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except QdrantServiceError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/insights", response_model=InsightResponse)
async def insights_endpoint(payload: InsightRequest) -> dict:
    """Generate structured AI insights grounded in an indexed document."""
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

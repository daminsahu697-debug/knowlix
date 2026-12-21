"""Semantic vector search routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from database.qdrant_client import QdrantServiceError
from schemas.response_schemas import SearchRequest, SearchResponse
from services.gemini_service import GeminiServiceError
from services.rag_service import run_semantic_search

router = APIRouter(tags=["search"])


@router.post("/api/v1/search", response_model=SearchResponse)
@router.post("/api/search", response_model=SearchResponse, include_in_schema=False)
async def search_endpoint(payload: SearchRequest) -> dict:
    """Search research passages using Gemini query embeddings and Qdrant cosine similarity."""
    try:
        return run_semantic_search(
            payload.query,
            document_ids=payload.document_ids,
            top_k=payload.top_k,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except QdrantServiceError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

"""Multi-document research paper comparison routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from database.qdrant_client import QdrantServiceError
from schemas.response_schemas import CompareRequest, CompareResponse
from services.comparison_service import compare_documents
from services.document_service import DocumentNotFoundError
from services.gemini_service import GeminiServiceError

router = APIRouter(tags=["comparison"])


@router.post("/api/v1/compare", response_model=CompareResponse)
@router.post("/api/compare", response_model=CompareResponse, include_in_schema=False)
async def compare_endpoint(payload: CompareRequest) -> dict:
    """Compare two or more indexed papers with separated source attributions."""
    try:
        return compare_documents(payload.document_ids)
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except QdrantServiceError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

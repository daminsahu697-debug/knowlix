"""Health and system status endpoints."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException

from config import get_settings
from database.qdrant_client import QdrantServiceError
from database.repository import get_vector_repository

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict[str, Any]:
    """Readiness probe verifying active vector store and Gemini configuration."""
    current = get_settings()
    try:
        repo = get_vector_repository()
        db_status = repo.init()
        return {
            "status": "ok",
            "service": "knowlix-api",
            "phase": "complete-rag-v1",
            "vector_db": {
                "backend": current.vector_backend,
                "mode": db_status["mode"],
                "collections_count": len(db_status["collections"]),
            },
            "gemini_configured": current.gemini_configured,
            "models": {
                "chat": current.gemini_model,
                "embedding": current.gemini_embedding_model,
            },
        }
    except QdrantServiceError as exc:
        logger.exception("Health check failed")
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/api/v1/status")
@router.get("/api/database/status", include_in_schema=False)
async def api_status() -> dict[str, Any]:
    """Detailed system status without leaking secrets or internal host paths."""
    current = get_settings()
    try:
        repo = get_vector_repository()
        db_status = repo.init()
        target_col = current.collection_name
        exists = repo.exists()
        info = repo.info() if exists else None
        return {
            "status": "ok",
            "version": "1.0.0",
            "qdrant": {
                "backend": current.vector_backend,
                "mode": db_status["mode"],
                "collection_name": target_col,
                "collection_exists": exists,
                "points_count": info["points_count"] if info else 0,
                "vector_size": info["vector_size"] if info else None,
                "distance": info["distance"] if info else None,
            },
            "gemini": {
                "configured": current.gemini_configured,
                "chat_model": current.gemini_model,
                "embedding_model": current.gemini_embedding_model,
            },
            "rag_config": {
                "top_k": current.rag_top_k,
                "score_threshold": current.rag_score_threshold,
                "chunk_size": current.chunk_size,
                "chunk_overlap": current.chunk_overlap,
                "max_upload_size_mb": current.max_upload_size_mb,
            },
            "auth_note": "Single-user local MVP; authentication and multi-user isolation are not yet enabled.",
        }
    except QdrantServiceError as exc:
        logger.exception("Status check failed")
        raise HTTPException(status_code=503, detail=str(exc)) from exc

"""Workspace statistics and recent activity routes."""

from __future__ import annotations

from fastapi import APIRouter

from database.document_store import get_workspace_stats, list_activities
from database.repository import get_vector_repository
from schemas.response_schemas import ActivityOut, StatsOut

router = APIRouter(tags=["workspace"])


@router.get("/api/v1/stats", response_model=StatsOut)
@router.get("/api/stats", response_model=StatsOut, include_in_schema=False)
async def stats_endpoint() -> dict:
    """Return real persisted counts backed by SQLite and Qdrant."""
    repo = get_vector_repository()
    qdrant_points = repo.info().get("points_count", 0) if repo.exists() else 0
    return get_workspace_stats(indexed_chunks_override=qdrant_points)


@router.get("/api/v1/activity", response_model=list[ActivityOut])
@router.get("/api/activity", response_model=list[ActivityOut], include_in_schema=False)
async def activity_endpoint(limit: int = 20) -> list[dict]:
    """Return recent user and pipeline activity events."""
    return list_activities(limit=max(1, min(limit, 100)))

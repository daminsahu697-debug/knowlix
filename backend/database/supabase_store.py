"""Persistent Supabase (PostgreSQL + pgvector) vector and metadata store.

Connects over HTTPS using the official ``supabase`` Python SDK so it works
cleanly on Render free tier without IPv6/direct-Postgres connection issues.
Requires ``SUPABASE_URL`` and ``SUPABASE_KEY`` (service_role key on server only).
"""

from __future__ import annotations

import logging
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

from config import get_settings
from database.qdrant_client import (
    InvalidVectorDimensionError,
    QdrantServiceError,
    infer_embedding_dimension,
)

logger = logging.getLogger(__name__)

_client_lock = threading.RLock()
_supabase_client: Any = None
_active_url: str | None = None

DOCS_TABLE = "knowlix_documents"
CHUNKS_TABLE = "knowlix_chunks"
ACTIVITIES_TABLE = "knowlix_activities"
SESSIONS_TABLE = "knowlix_chat_sessions"
MESSAGES_TABLE = "knowlix_chat_messages"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _resolve_collection(collection_name: str | None) -> str:
    return (collection_name or get_settings().collection_name).strip()


def get_supabase_client() -> Any:
    """Return a shared singleton Supabase client for the FastAPI process."""
    global _supabase_client, _active_url

    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_key:
        raise QdrantServiceError(
            "SUPABASE_URL and SUPABASE_KEY must be set when VECTOR_BACKEND='supabase'."
        )

    with _client_lock:
        if _supabase_client is not None and _active_url == settings.supabase_url:
            return _supabase_client

        try:
            from supabase import create_client
        except ImportError as exc:
            raise QdrantServiceError(
                "The 'supabase' package is not installed. Run: pip install -r requirements.txt"
            ) from exc

        try:
            _supabase_client = create_client(settings.supabase_url, settings.supabase_key)
            _active_url = settings.supabase_url
            logger.info("Initialized Supabase client for KNOWLIX persistence")
            return _supabase_client
        except Exception as exc:
            raise QdrantServiceError(f"Failed initializing Supabase client: {exc}") from exc


def reset_supabase_client() -> None:
    """Reset cached Supabase client (used in automated tests)."""
    global _supabase_client, _active_url
    with _client_lock:
        _supabase_client = None
        _active_url = None


# ---------------------------------------------------------------------------
# Vector Repository Operations
# ---------------------------------------------------------------------------

def init_supabase_vector_store() -> dict[str, Any]:
    client = get_supabase_client()
    collection = _resolve_collection(None)
    try:
        resp = (
            client.table(CHUNKS_TABLE)
            .select("point_id", count="exact")
            .eq("collection_name", collection)
            .limit(1)
            .execute()
        )
        has_points = bool(resp.count and resp.count > 0)
        return {
            "mode": "supabase_pgvector",
            "storage_path": "supabase",
            "collections": [collection] if has_points else [],
        }
    except Exception as exc:
        logger.exception("Supabase readiness check failed")
        raise QdrantServiceError(
            f"Supabase readiness check failed. Did you run supabase_schema.sql? ({exc})"
        ) from exc


def supabase_collection_exists(collection_name: str | None = None) -> bool:
    client = get_supabase_client()
    name = _resolve_collection(collection_name)
    resp = (
        client.table(CHUNKS_TABLE)
        .select("point_id", count="exact")
        .eq("collection_name", name)
        .limit(1)
        .execute()
    )
    return bool(resp.count and resp.count > 0)


def supabase_create_collection(vector_size: int, collection_name: str | None = None) -> bool:
    if not isinstance(vector_size, int) or isinstance(vector_size, bool) or vector_size <= 0:
        raise InvalidVectorDimensionError(
            f"vector_size must be a positive integer (got {vector_size!r})."
        )
    # Schema table knowlix_chunks uses pgvector column vector(3072) for gemini-embedding-001.
    return False


def supabase_upsert_vectors(
    records: Sequence[Mapping[str, Any]],
    *,
    collection_name: str | None = None,
    auto_create: bool = True,  # noqa: ARG001
) -> int:
    if not records:
        return 0
    vectors = [r["vector"] for r in records]
    dim = infer_embedding_dimension(vectors)
    name = _resolve_collection(collection_name)
    client = get_supabase_client()
    now = _utc_now()

    rows = []
    for item in records:
        point_id = str(item.get("id") or uuid.uuid4()).strip()
        payload = dict(item.get("payload") or {})
        doc_id = str(payload.get("document_id") or "")
        rows.append(
            {
                "point_id": point_id,
                "collection_name": name,
                "document_id": doc_id,
                "embedding": list(item["vector"]),
                "vector_size": dim,
                "payload": payload,
                "updated_at": now,
            }
        )

    try:
        # Upsert in modest chunks so payloads stay crisp over HTTPS.
        batch_size = 25
        for start in range(0, len(rows), batch_size):
            client.table(CHUNKS_TABLE).upsert(
                rows[start : start + batch_size], on_conflict="point_id"
            ).execute()
        return len(rows)
    except Exception as exc:
        raise QdrantServiceError(f"Supabase vector upsert failed: {exc}") from exc


def supabase_search_similar(
    query_vector: Sequence[float],
    *,
    limit: int = 5,
    collection_name: str | None = None,
    document_id: str | None = None,
    document_ids: Sequence[str] | None = None,
    score_threshold: float | None = None,
) -> list[dict[str, Any]]:
    if not query_vector:
        raise InvalidVectorDimensionError("query_vector must not be empty.")
    if limit <= 0:
        raise ValueError("limit must be a positive integer.")

    name = _resolve_collection(collection_name)
    client = get_supabase_client()

    filter_ids: list[str] | None = None
    if document_id:
        filter_ids = [document_id]
    elif document_ids:
        filter_ids = list(document_ids)

    try:
        resp = client.rpc(
            "match_knowlix_chunks",
            {
                "query_embedding": list(query_vector),
                "target_collection": name,
                "match_count": limit,
                "filter_document_ids": filter_ids,
                "min_score": score_threshold,
            },
        ).execute()
        return [
            {
                "id": str(row["point_id"]),
                "score": float(row["score"]),
                "payload": dict(row.get("payload") or {}),
            }
            for row in (resp.data or [])
        ]
    except Exception as exc:
        raise QdrantServiceError(f"Supabase similarity search failed: {exc}") from exc


def supabase_delete_document_vectors(
    document_id: str,
    collection_name: str | None = None,
) -> bool:
    if not document_id or not document_id.strip():
        raise ValueError("document_id must be a non-empty string.")
    name = _resolve_collection(collection_name)
    client = get_supabase_client()
    try:
        (
            client.table(CHUNKS_TABLE)
            .delete()
            .eq("collection_name", name)
            .eq("document_id", document_id.strip())
            .execute()
        )
        return True
    except Exception as exc:
        raise QdrantServiceError(f"Supabase vector deletion failed: {exc}") from exc


def supabase_get_collection_info(collection_name: str | None = None) -> dict[str, Any]:
    name = _resolve_collection(collection_name)
    client = get_supabase_client()
    resp = (
        client.table(CHUNKS_TABLE)
        .select("vector_size", count="exact")
        .eq("collection_name", name)
        .limit(1)
        .execute()
    )
    count = int(resp.count or 0)
    vec_size = int(resp.data[0]["vector_size"]) if resp.data else None
    return {
        "name": name,
        "exists": count > 0,
        "mode": "supabase_pgvector",
        "status": "green",
        "points_count": count,
        "indexed_vectors_count": count,
        "vector_size": vec_size,
        "distance": "Cosine",
    }


# ---------------------------------------------------------------------------
# Metadata, Activity, and Chat Persistence Operations
# ---------------------------------------------------------------------------

def sb_find_document_by_hash(file_hash: str) -> dict[str, Any] | None:
    if not file_hash:
        return None
    client = get_supabase_client()
    resp = (
        client.table(DOCS_TABLE)
        .select("*")
        .eq("file_hash", file_hash)
        .eq("status", "indexed")
        .limit(1)
        .execute()
    )
    return resp.data[0] if resp.data else None


def sb_create_document_record(
    *,
    doc_id: str,
    name: str,
    file_path: str | None,
    file_hash: str | None = None,
    size_bytes: int,
    status: str = "processing",
) -> dict[str, Any]:
    client = get_supabase_client()
    payload = {
        "id": doc_id,
        "name": name,
        "file_path": file_path,
        "file_hash": file_hash,
        "size_bytes": size_bytes,
        "status": status,
        "uploaded_at": _utc_now(),
    }
    resp = client.table(DOCS_TABLE).insert(payload).execute()
    return resp.data[0]


def sb_update_document_record(doc_id: str, **updates: Any) -> dict[str, Any] | None:
    clean = {k: v for k, v in updates.items() if v is not None}
    if not clean:
        return sb_get_document_record(doc_id)
    client = get_supabase_client()
    resp = client.table(DOCS_TABLE).update(clean).eq("id", doc_id).execute()
    return resp.data[0] if resp.data else None


def sb_get_document_record(doc_id: str) -> dict[str, Any] | None:
    client = get_supabase_client()
    resp = client.table(DOCS_TABLE).select("*").eq("id", doc_id).limit(1).execute()
    return resp.data[0] if resp.data else None


def sb_list_document_records() -> list[dict[str, Any]]:
    client = get_supabase_client()
    resp = (
        client.table(DOCS_TABLE)
        .select("*")
        .order("uploaded_at", desc=True)
        .execute()
    )
    return list(resp.data or [])


def sb_delete_document_record(doc_id: str) -> dict[str, Any] | None:
    existing = sb_get_document_record(doc_id)
    if not existing:
        return None
    client = get_supabase_client()
    client.table(DOCS_TABLE).delete().eq("id", doc_id).execute()
    return existing


def sb_record_activity(activity_type: str, title: str, detail: str = "") -> dict[str, Any]:
    client = get_supabase_client()
    entry = {
        "id": f"act_{uuid.uuid4().hex[:10]}",
        "type": activity_type,
        "title": title,
        "detail": detail,
        "timestamp": _utc_now(),
    }
    client.table(ACTIVITIES_TABLE).insert(entry).execute()
    return entry


def sb_list_activities(limit: int = 20) -> list[dict[str, Any]]:
    client = get_supabase_client()
    resp = (
        client.table(ACTIVITIES_TABLE)
        .select("*")
        .order("timestamp", desc=True)
        .limit(limit)
        .execute()
    )
    return list(resp.data or [])


def sb_ensure_chat_session(
    session_id: str | None,
    title: str,
    selected_doc_ids: list[str] | None = None,
) -> dict[str, Any]:
    client = get_supabase_client()
    now = _utc_now()
    sid = (
        session_id.strip()
        if session_id and session_id.strip()
        else f"sess_{uuid.uuid4().hex[:10]}"
    )
    existing = (
        client.table(SESSIONS_TABLE).select("*").eq("id", sid).limit(1).execute()
    )
    if existing.data:
        resp = (
            client.table(SESSIONS_TABLE)
            .update({"selected_doc_ids": selected_doc_ids or [], "updated_at": now})
            .eq("id", sid)
            .execute()
        )
        return resp.data[0]
    resp = (
        client.table(SESSIONS_TABLE)
        .insert(
            {
                "id": sid,
                "title": title,
                "selected_doc_ids": selected_doc_ids or [],
                "created_at": now,
                "updated_at": now,
            }
        )
        .execute()
    )
    return resp.data[0]


def sb_add_chat_message(
    *,
    session_id: str,
    role: str,
    content: str,
    citations: list[dict[str, Any]] | None = None,
    verification: dict[str, Any] | None = None,
    follow_up_questions: list[str] | None = None,
) -> dict[str, Any]:
    client = get_supabase_client()
    now = _utc_now()
    entry = {
        "id": f"msg_{uuid.uuid4().hex[:10]}",
        "session_id": session_id,
        "role": role,
        "content": content,
        "citations": citations or [],
        "verification": verification,
        "follow_up_questions": follow_up_questions or [],
        "timestamp": now,
    }
    client.table(MESSAGES_TABLE).insert(entry).execute()
    client.table(SESSIONS_TABLE).update({"updated_at": now}).eq("id", session_id).execute()
    return entry


def _hydrate_sb_session(client: Any, session_row: dict[str, Any]) -> dict[str, Any]:
    msgs_resp = (
        client.table(MESSAGES_TABLE)
        .select("*")
        .eq("session_id", session_row["id"])
        .order("timestamp", desc=False)
        .execute()
    )
    return {
        "id": session_row["id"],
        "title": session_row["title"],
        "selected_doc_ids": session_row.get("selected_doc_ids") or [],
        "created_at": session_row["created_at"],
        "updated_at": session_row["updated_at"],
        "messages": [
            {
                "id": m["id"],
                "role": m["role"],
                "content": m["content"],
                "citations": m.get("citations") or [],
                "verification": m.get("verification"),
                "follow_up_questions": m.get("follow_up_questions") or [],
                "timestamp": m["timestamp"],
            }
            for m in (msgs_resp.data or [])
        ],
    }


def sb_list_chat_sessions() -> list[dict[str, Any]]:
    client = get_supabase_client()
    resp = (
        client.table(SESSIONS_TABLE)
        .select("*")
        .order("updated_at", desc=True)
        .execute()
    )
    return [_hydrate_sb_session(client, s) for s in (resp.data or [])]


def sb_get_chat_session(session_id: str) -> dict[str, Any] | None:
    client = get_supabase_client()
    resp = (
        client.table(SESSIONS_TABLE).select("*").eq("id", session_id).limit(1).execute()
    )
    if not resp.data:
        return None
    return _hydrate_sb_session(client, resp.data[0])


def sb_delete_chat_session(session_id: str) -> bool:
    existing = sb_get_chat_session(session_id)
    if not existing:
        return False
    client = get_supabase_client()
    client.table(SESSIONS_TABLE).delete().eq("id", session_id).execute()
    return True


def sb_get_workspace_stats(indexed_chunks_override: int | None = None) -> dict[str, int]:
    client = get_supabase_client()
    docs_resp = client.table(DOCS_TABLE).select("chunk_count", count="exact").execute()
    sessions_resp = client.table(SESSIONS_TABLE).select("id", count="exact").execute()
    user_q_resp = (
        client.table(MESSAGES_TABLE)
        .select("id", count="exact")
        .eq("role", "user")
        .execute()
    )
    asst_resp = (
        client.table(MESSAGES_TABLE)
        .select("id", count="exact")
        .eq("role", "assistant")
        .execute()
    )
    total_chunks = sum(int(r.get("chunk_count") or 0) for r in (docs_resp.data or []))
    return {
        "total_documents": int(docs_resp.count or 0),
        "indexed_chunks": int(
            indexed_chunks_override if indexed_chunks_override is not None else total_chunks
        ),
        "research_sessions": int(sessions_resp.count or 0),
        "research_questions": int(user_q_resp.count or 0),
        "questions_answered": int(asst_resp.count or 0),
    }

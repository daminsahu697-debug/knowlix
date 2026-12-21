"""Persistent SQLite metadata store for KNOWLIX documents, activity, and chat."""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import get_settings
from database import supabase_store

_db_lock = threading.RLock()


def _use_supabase() -> bool:
    return get_settings().vector_backend == "supabase"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_db_path() -> Path:
    return get_settings().metadata_db_path


@contextmanager
def _connect():
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        with conn:
            yield conn
    finally:
        conn.close()


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def init_document_store() -> Path | None:
    """Create tables and safely migrate any missing columns on existing DBs."""
    if _use_supabase():
        supabase_store.get_supabase_client()
        return None
    db_path = get_db_path()
    with _db_lock:
        with _connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    file_path TEXT,
                    file_hash TEXT,
                    size_bytes INTEGER NOT NULL,
                    page_count INTEGER,
                    extracted_chars INTEGER NOT NULL DEFAULT 0,
                    chunk_count INTEGER NOT NULL DEFAULT 0,
                    embedded_chunks INTEGER NOT NULL DEFAULT 0,
                    processing_duration_ms INTEGER,
                    embedding_model TEXT,
                    vector_size INTEGER,
                    status TEXT NOT NULL,
                    error_message TEXT,
                    uploaded_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS activities (
                    id TEXT PRIMARY KEY,
                    type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    detail TEXT NOT NULL DEFAULT '',
                    timestamp TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    selected_doc_ids TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    citations TEXT NOT NULL DEFAULT '[]',
                    verification TEXT,
                    follow_up_questions TEXT NOT NULL DEFAULT '[]',
                    timestamp TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
                );
                """
            )
            # Safe additive migrations for DBs created before this update.
            _ensure_column(conn, "documents", "file_hash", "TEXT")
            _ensure_column(conn, "documents", "extracted_chars", "INTEGER NOT NULL DEFAULT 0")
            _ensure_column(conn, "documents", "embedded_chunks", "INTEGER NOT NULL DEFAULT 0")
            _ensure_column(conn, "documents", "processing_duration_ms", "INTEGER")
            _ensure_column(conn, "chat_messages", "verification", "TEXT")
            _ensure_column(conn, "chat_messages", "follow_up_questions", "TEXT NOT NULL DEFAULT '[]'")
    return db_path


def _row_to_document(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "file_path": row["file_path"],
        "file_hash": row["file_hash"],
        "size_bytes": int(row["size_bytes"]),
        "page_count": row["page_count"],
        "extracted_chars": int(row["extracted_chars"] or 0),
        "chunk_count": int(row["chunk_count"] or 0),
        "embedded_chunks": int(row["embedded_chunks"] or 0),
        "processing_duration_ms": row["processing_duration_ms"],
        "embedding_model": row["embedding_model"],
        "vector_size": row["vector_size"],
        "status": row["status"],
        "error_message": row["error_message"],
        "uploaded_at": row["uploaded_at"],
    }


def find_document_by_hash(file_hash: str) -> dict[str, Any] | None:
    """Return an existing indexed/processing document matching SHA-256 hash."""
    if _use_supabase():
        return supabase_store.sb_find_document_by_hash(file_hash)
    if not file_hash:
        return None
    init_document_store()
    with _db_lock:
        with _connect() as conn:
            row = conn.execute(
                "SELECT * FROM documents WHERE file_hash = ? AND status = 'indexed' LIMIT 1",
                (file_hash,),
            ).fetchone()
    return _row_to_document(row) if row else None


def create_document_record(
    *,
    doc_id: str,
    name: str,
    file_path: str | None,
    file_hash: str | None = None,
    size_bytes: int,
    status: str = "processing",
) -> dict[str, Any]:
    if _use_supabase():
        return supabase_store.sb_create_document_record(
            doc_id=doc_id,
            name=name,
            file_path=file_path,
            file_hash=file_hash,
            size_bytes=size_bytes,
            status=status,
        )
    init_document_store()
    now = _utc_now()
    with _db_lock:
        with _connect() as conn:
            conn.execute(
                """
                INSERT INTO documents (id, name, file_path, file_hash, size_bytes, status, uploaded_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (doc_id, name, file_path, file_hash, size_bytes, status, now),
            )
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    return _row_to_document(row)


def update_document_record(
    doc_id: str,
    *,
    page_count: int | None = None,
    extracted_chars: int | None = None,
    chunk_count: int | None = None,
    embedded_chunks: int | None = None,
    processing_duration_ms: int | None = None,
    embedding_model: str | None = None,
    vector_size: int | None = None,
    status: str | None = None,
    error_message: str | None = None,
) -> dict[str, Any] | None:
    if _use_supabase():
        return supabase_store.sb_update_document_record(
            doc_id,
            page_count=page_count,
            extracted_chars=extracted_chars,
            chunk_count=chunk_count,
            embedded_chunks=embedded_chunks,
            processing_duration_ms=processing_duration_ms,
            embedding_model=embedding_model,
            vector_size=vector_size,
            status=status,
            error_message=error_message,
        )
    init_document_store()
    mapping = {
        "page_count": page_count,
        "extracted_chars": extracted_chars,
        "chunk_count": chunk_count,
        "embedded_chunks": embedded_chunks,
        "processing_duration_ms": processing_duration_ms,
        "embedding_model": embedding_model,
        "vector_size": vector_size,
        "status": status,
        "error_message": error_message,
    }
    fields: list[str] = []
    values: list[Any] = []
    for col, val in mapping.items():
        if val is not None:
            fields.append(f"{col} = ?")
            values.append(val)
    if not fields:
        return get_document_record(doc_id)

    values.append(doc_id)
    with _db_lock:
        with _connect() as conn:
            conn.execute(
                f"UPDATE documents SET {', '.join(fields)} WHERE id = ?",
                values,
            )
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    return _row_to_document(row) if row else None


def get_document_record(doc_id: str) -> dict[str, Any] | None:
    if _use_supabase():
        return supabase_store.sb_get_document_record(doc_id)
    init_document_store()
    with _db_lock:
        with _connect() as conn:
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    return _row_to_document(row) if row else None


def list_document_records() -> list[dict[str, Any]]:
    if _use_supabase():
        return supabase_store.sb_list_document_records()
    init_document_store()
    with _db_lock:
        with _connect() as conn:
            rows = conn.execute(
                "SELECT * FROM documents ORDER BY uploaded_at DESC"
            ).fetchall()
    return [_row_to_document(r) for r in rows]


def delete_document_record(doc_id: str) -> dict[str, Any] | None:
    if _use_supabase():
        return supabase_store.sb_delete_document_record(doc_id)
    init_document_store()
    with _db_lock:
        with _connect() as conn:
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
            if not row:
                return None
            conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    return _row_to_document(row)


def record_activity(activity_type: str, title: str, detail: str = "") -> dict[str, Any]:
    if _use_supabase():
        return supabase_store.sb_record_activity(activity_type, title, detail)
    init_document_store()
    entry = {
        "id": f"act_{uuid.uuid4().hex[:10]}",
        "type": activity_type,
        "title": title,
        "detail": detail,
        "timestamp": _utc_now(),
    }
    with _db_lock:
        with _connect() as conn:
            conn.execute(
                """
                INSERT INTO activities (id, type, title, detail, timestamp)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    entry["id"],
                    entry["type"],
                    entry["title"],
                    entry["detail"],
                    entry["timestamp"],
                ),
            )
    return entry


def list_activities(limit: int = 20) -> list[dict[str, Any]]:
    if _use_supabase():
        return supabase_store.sb_list_activities(limit=limit)
    init_document_store()
    with _db_lock:
        with _connect() as conn:
            rows = conn.execute(
                "SELECT * FROM activities ORDER BY timestamp DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [dict(r) for r in rows]


def ensure_chat_session(
    session_id: str | None,
    title: str,
    selected_doc_ids: list[str] | None = None,
) -> dict[str, Any]:
    if _use_supabase():
        return supabase_store.sb_ensure_chat_session(session_id, title, selected_doc_ids)
    init_document_store()
    now = _utc_now()
    sid = (
        session_id.strip()
        if session_id and session_id.strip()
        else f"sess_{uuid.uuid4().hex[:10]}"
    )
    docs_json = json.dumps(selected_doc_ids or [])
    with _db_lock:
        with _connect() as conn:
            existing = conn.execute(
                "SELECT * FROM chat_sessions WHERE id = ?", (sid,)
            ).fetchone()
            if existing:
                conn.execute(
                    "UPDATE chat_sessions SET selected_doc_ids = ?, updated_at = ? WHERE id = ?",
                    (docs_json, now, sid),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO chat_sessions (id, title, selected_doc_ids, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (sid, title, docs_json, now, now),
                )
            row = conn.execute("SELECT * FROM chat_sessions WHERE id = ?", (sid,)).fetchone()
    return {
        "id": row["id"],
        "title": row["title"],
        "selected_doc_ids": json.loads(row["selected_doc_ids"] or "[]"),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def add_chat_message(
    *,
    session_id: str,
    role: str,
    content: str,
    citations: list[dict[str, Any]] | None = None,
    verification: dict[str, Any] | None = None,
    follow_up_questions: list[str] | None = None,
) -> dict[str, Any]:
    if _use_supabase():
        return supabase_store.sb_add_chat_message(
            session_id=session_id,
            role=role,
            content=content,
            citations=citations,
            verification=verification,
            follow_up_questions=follow_up_questions,
        )
    init_document_store()
    msg_id = f"msg_{uuid.uuid4().hex[:10]}"
    now = _utc_now()
    with _db_lock:
        with _connect() as conn:
            conn.execute(
                """
                INSERT INTO chat_messages
                    (id, session_id, role, content, citations, verification, follow_up_questions, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    msg_id,
                    session_id,
                    role,
                    content,
                    json.dumps(citations or []),
                    json.dumps(verification) if verification else None,
                    json.dumps(follow_up_questions or []),
                    now,
                ),
            )
            conn.execute(
                "UPDATE chat_sessions SET updated_at = ? WHERE id = ?",
                (now, session_id),
            )
    return {
        "id": msg_id,
        "session_id": session_id,
        "role": role,
        "content": content,
        "citations": citations or [],
        "verification": verification,
        "follow_up_questions": follow_up_questions or [],
        "timestamp": now,
    }


def _hydrate_session(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    msgs = conn.execute(
        "SELECT * FROM chat_messages WHERE session_id = ? ORDER BY timestamp ASC",
        (row["id"],),
    ).fetchall()
    return {
        "id": row["id"],
        "title": row["title"],
        "selected_doc_ids": json.loads(row["selected_doc_ids"] or "[]"),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "messages": [
            {
                "id": m["id"],
                "role": m["role"],
                "content": m["content"],
                "citations": json.loads(m["citations"] or "[]"),
                "verification": json.loads(m["verification"]) if m["verification"] else None,
                "follow_up_questions": json.loads(m["follow_up_questions"] or "[]"),
                "timestamp": m["timestamp"],
            }
            for m in msgs
        ],
    }


def list_chat_sessions() -> list[dict[str, Any]]:
    if _use_supabase():
        return supabase_store.sb_list_chat_sessions()
    init_document_store()
    with _db_lock:
        with _connect() as conn:
            rows = conn.execute(
                "SELECT * FROM chat_sessions ORDER BY updated_at DESC"
            ).fetchall()
            return [_hydrate_session(conn, r) for r in rows]


def get_chat_session(session_id: str) -> dict[str, Any] | None:
    if _use_supabase():
        return supabase_store.sb_get_chat_session(session_id)
    init_document_store()
    with _db_lock:
        with _connect() as conn:
            row = conn.execute(
                "SELECT * FROM chat_sessions WHERE id = ?", (session_id,)
            ).fetchone()
            return _hydrate_session(conn, row) if row else None


def delete_chat_session(session_id: str) -> bool:
    if _use_supabase():
        return supabase_store.sb_delete_chat_session(session_id)
    init_document_store()
    with _db_lock:
        with _connect() as conn:
            cur = conn.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))
            return cur.rowcount > 0


def get_workspace_stats(indexed_chunks_override: int | None = None) -> dict[str, int]:
    if _use_supabase():
        return supabase_store.sb_get_workspace_stats(
            indexed_chunks_override=indexed_chunks_override
        )
    init_document_store()
    with _db_lock:
        with _connect() as conn:
            total_docs = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            total_chunks = conn.execute(
                "SELECT COALESCE(SUM(chunk_count), 0) FROM documents"
            ).fetchone()[0]
            total_sessions = conn.execute("SELECT COUNT(*) FROM chat_sessions").fetchone()[0]
            research_questions = conn.execute(
                "SELECT COUNT(*) FROM chat_messages WHERE role = 'user'"
            ).fetchone()[0]
            questions_answered = conn.execute(
                "SELECT COUNT(*) FROM chat_messages WHERE role = 'assistant'"
            ).fetchone()[0]
    return {
        "total_documents": int(total_docs),
        "indexed_chunks": int(
            indexed_chunks_override
            if indexed_chunks_override is not None
            else total_chunks
        ),
        "research_sessions": int(total_sessions),
        "research_questions": int(research_questions),
        "questions_answered": int(questions_answered),
    }

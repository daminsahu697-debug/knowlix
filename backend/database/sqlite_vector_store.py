"""Zero-dependency persistent vector store backed by SQLite + NumPy.

Works identically on Windows local development and Render free-tier web services
without Docker, Qdrant Cloud, or extra SaaS accounts.

Stores float32 embedding vectors as binary BLOBs alongside JSON metadata
payloads inside the KNOWLIX SQLite database, computing exact cosine similarity
with NumPy. Never hardcodes an embedding dimension.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

import numpy as np

from config import get_settings
from database.qdrant_client import (
    CollectionNotFoundError,
    InvalidVectorDimensionError,
    QdrantServiceError,
    infer_embedding_dimension,
)

logger = logging.getLogger(__name__)

_store_lock = threading.RLock()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def _connect():
    db_path = get_settings().metadata_db_path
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


def _ensure_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS vector_collections (
            name TEXT PRIMARY KEY,
            vector_size INTEGER NOT NULL,
            distance TEXT NOT NULL DEFAULT 'Cosine',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS vector_points (
            collection_name TEXT NOT NULL,
            point_id TEXT NOT NULL,
            document_id TEXT NOT NULL DEFAULT '',
            vector BLOB NOT NULL,
            vector_size INTEGER NOT NULL,
            payload TEXT NOT NULL DEFAULT '{}',
            updated_at TEXT NOT NULL,
            PRIMARY KEY (collection_name, point_id),
            FOREIGN KEY (collection_name) REFERENCES vector_collections(name) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_vector_points_doc
            ON vector_points (collection_name, document_id);
        """
    )


def _normalize_id(raw_id: int | str | None) -> str:
    if raw_id is None:
        return str(uuid.uuid4())
    return str(raw_id).strip()


def _vec_to_blob(vec: Sequence[float]) -> bytes:
    arr = np.asarray(vec, dtype=np.float32)
    return arr.tobytes()


def _blob_to_vec(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)


def _resolve_collection(collection_name: str | None) -> str:
    return (collection_name or get_settings().collection_name).strip()


def init_sqlite_vector_store() -> dict[str, Any]:
    """Ensure SQLite vector tables exist and return safe status metadata."""
    with _store_lock:
        with _connect() as conn:
            _ensure_tables(conn)
            rows = conn.execute("SELECT name FROM vector_collections ORDER BY name").fetchall()
    return {
        "mode": "sqlite_local",
        "storage_path": str(get_settings().metadata_db_path.name),
        "collections": [r["name"] for r in rows],
    }


def sqlite_collection_exists(collection_name: str | None = None) -> bool:
    name = _resolve_collection(collection_name)
    with _store_lock:
        with _connect() as conn:
            _ensure_tables(conn)
            row = conn.execute(
                "SELECT 1 FROM vector_collections WHERE name = ?", (name,)
            ).fetchone()
            return row is not None


def sqlite_create_collection(
    vector_size: int,
    collection_name: str | None = None,
) -> bool:
    if not isinstance(vector_size, int) or isinstance(vector_size, bool) or vector_size <= 0:
        raise InvalidVectorDimensionError(
            f"vector_size must be a positive integer (got {vector_size!r})."
        )
    name = _resolve_collection(collection_name)
    with _store_lock:
        with _connect() as conn:
            _ensure_tables(conn)
            row = conn.execute(
                "SELECT vector_size FROM vector_collections WHERE name = ?", (name,)
            ).fetchone()
            if row is not None:
                existing = int(row["vector_size"])
                if existing != vector_size:
                    raise InvalidVectorDimensionError(
                        f"Collection '{name}' already exists with vector size {existing}, "
                        f"which does not match incoming size {vector_size}."
                    )
                return False
            conn.execute(
                """
                INSERT INTO vector_collections (name, vector_size, distance, created_at)
                VALUES (?, ?, 'Cosine', ?)
                """,
                (name, vector_size, _utc_now()),
            )
            logger.info(
                "Created SQLite vector collection '%s' (vector_size=%d)",
                name,
                vector_size,
            )
            return True


def sqlite_upsert_vectors(
    records: Sequence[Mapping[str, Any]],
    *,
    collection_name: str | None = None,
    auto_create: bool = True,
) -> int:
    if not records:
        return 0
    vectors = [r["vector"] for r in records]
    dim = infer_embedding_dimension(vectors)
    name = _resolve_collection(collection_name)

    with _store_lock:
        with _connect() as conn:
            _ensure_tables(conn)
            row = conn.execute(
                "SELECT vector_size FROM vector_collections WHERE name = ?", (name,)
            ).fetchone()
            if row is None:
                if not auto_create:
                    raise CollectionNotFoundError(f"Collection '{name}' does not exist.")
                conn.execute(
                    """
                    INSERT INTO vector_collections (name, vector_size, distance, created_at)
                    VALUES (?, ?, 'Cosine', ?)
                    """,
                    (name, dim, _utc_now()),
                )
            else:
                existing = int(row["vector_size"])
                if existing != dim:
                    raise InvalidVectorDimensionError(
                        f"Incoming vector size {dim} does not match collection "
                        f"'{name}' vector size {existing}."
                    )

            now = _utc_now()
            for item in records:
                point_id = _normalize_id(item.get("id"))
                payload = dict(item.get("payload") or {})
                doc_id = str(payload.get("document_id") or "")
                conn.execute(
                    """
                    INSERT INTO vector_points
                        (collection_name, point_id, document_id, vector, vector_size, payload, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(collection_name, point_id) DO UPDATE SET
                        document_id = excluded.document_id,
                        vector = excluded.vector,
                        vector_size = excluded.vector_size,
                        payload = excluded.payload,
                        updated_at = excluded.updated_at
                    """,
                    (
                        name,
                        point_id,
                        doc_id,
                        _vec_to_blob(item["vector"]),
                        dim,
                        json.dumps(payload),
                        now,
                    ),
                )
    return len(records)


def sqlite_search_similar(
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
    with _store_lock:
        with _connect() as conn:
            _ensure_tables(conn)
            col = conn.execute(
                "SELECT vector_size FROM vector_collections WHERE name = ?", (name,)
            ).fetchone()
            if col is None:
                raise CollectionNotFoundError(f"Collection '{name}' does not exist.")
            expected_dim = int(col["vector_size"])
            if len(query_vector) != expected_dim:
                raise InvalidVectorDimensionError(
                    f"Query vector dimension {len(query_vector)} does not match "
                    f"collection '{name}' dimension {expected_dim}."
                )

            if document_id:
                rows = conn.execute(
                    """
                    SELECT point_id, vector, payload
                    FROM vector_points
                    WHERE collection_name = ? AND document_id = ?
                    """,
                    (name, document_id),
                ).fetchall()
            elif document_ids:
                ids = list(document_ids)
                placeholders = ",".join("?" for _ in ids)
                rows = conn.execute(
                    f"""
                    SELECT point_id, vector, payload
                    FROM vector_points
                    WHERE collection_name = ? AND document_id IN ({placeholders})
                    """,
                    [name, *ids],
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT point_id, vector, payload
                    FROM vector_points
                    WHERE collection_name = ?
                    """,
                    (name,),
                ).fetchall()

    if not rows:
        return []

    q = np.asarray(query_vector, dtype=np.float32)
    q_norm = float(np.linalg.norm(q))
    if q_norm == 0.0:
        return []
    q_unit = q / q_norm

    matrix = np.vstack([_blob_to_vec(r["vector"]) for r in rows])
    norms = np.linalg.norm(matrix, axis=1)
    safe_norms = np.where(norms == 0.0, 1.0, norms)
    scores = (matrix @ q_unit) / safe_norms

    scored_indices = np.argsort(scores)[::-1]
    results: list[dict[str, Any]] = []
    for idx in scored_indices:
        score = float(scores[idx])
        if score_threshold is not None and score < score_threshold:
            continue
        row = rows[int(idx)]
        results.append(
            {
                "id": str(row["point_id"]),
                "score": score,
                "payload": json.loads(row["payload"] or "{}"),
            }
        )
        if len(results) >= limit:
            break
    return results


def sqlite_delete_document_vectors(
    document_id: str,
    collection_name: str | None = None,
) -> bool:
    if not document_id or not document_id.strip():
        raise ValueError("document_id must be a non-empty string.")
    name = _resolve_collection(collection_name)
    with _store_lock:
        with _connect() as conn:
            _ensure_tables(conn)
            col = conn.execute(
                "SELECT 1 FROM vector_collections WHERE name = ?", (name,)
            ).fetchone()
            if col is None:
                raise CollectionNotFoundError(f"Collection '{name}' does not exist.")
            conn.execute(
                "DELETE FROM vector_points WHERE collection_name = ? AND document_id = ?",
                (name, document_id.strip()),
            )
    return True


def sqlite_get_collection_info(collection_name: str | None = None) -> dict[str, Any]:
    name = _resolve_collection(collection_name)
    with _store_lock:
        with _connect() as conn:
            _ensure_tables(conn)
            col = conn.execute(
                "SELECT name, vector_size, distance FROM vector_collections WHERE name = ?",
                (name,),
            ).fetchone()
            if col is None:
                raise CollectionNotFoundError(f"Collection '{name}' does not exist.")
            count = conn.execute(
                "SELECT COUNT(*) FROM vector_points WHERE collection_name = ?",
                (name,),
            ).fetchone()[0]
    return {
        "name": col["name"],
        "exists": True,
        "mode": "sqlite_local",
        "status": "green",
        "points_count": int(count),
        "indexed_vectors_count": int(count),
        "vector_size": int(col["vector_size"]),
        "distance": col["distance"],
    }

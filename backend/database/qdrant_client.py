"""Dual-mode Qdrant client manager (embedded local default + optional remote).

- ``QDRANT_MODE=local`` (default): uses ``QdrantClient(path=QDRANT_LOCAL_PATH)``
  with a single process-wide shared client so Windows never hits file locks and
  no Docker Desktop is required.
- ``QDRANT_MODE=remote``: connects to ``QDRANT_URL`` (+ optional ``QDRANT_API_KEY``)
  for Render/Qdrant Cloud production deployment.

No vector dimension is hardcoded; collection creation validates and uses the
exact dimension returned by the configured embedding model.
"""

from __future__ import annotations

import logging
import threading
import uuid
from pathlib import Path
from typing import Any, Mapping, Sequence

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from config import BACKEND_DIR, get_settings

logger = logging.getLogger(__name__)


class QdrantServiceError(RuntimeError):
    """Base exception for Qdrant operations."""


class CollectionNotFoundError(QdrantServiceError):
    """Raised when a target collection does not exist."""


class InvalidVectorDimensionError(ValueError, QdrantServiceError):
    """Raised when embedding dimensions are invalid or mismatched."""


_client_lock = threading.RLock()
_qdrant_client: QdrantClient | None = None
_active_target_key: str | None = None


def _resolve_collection_name(collection_name: str | None) -> str:
    return (collection_name or get_settings().collection_name).strip()


def _resolve_storage_path(storage_path: str | Path | None = None) -> Path:
    if storage_path is None:
        return get_settings().qdrant_storage_dir
    candidate = Path(storage_path).expanduser()
    if candidate.is_absolute():
        return candidate.resolve()
    return (BACKEND_DIR / candidate).resolve()


def _normalize_point_id(raw_id: int | str | None) -> int | str:
    if raw_id is None:
        return str(uuid.uuid4())
    if isinstance(raw_id, int) and raw_id >= 0:
        return raw_id
    raw_str = str(raw_id).strip()
    try:
        return str(uuid.UUID(raw_str))
    except ValueError:
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"knowlix:{raw_str}"))


def infer_embedding_dimension(embeddings: Sequence[Sequence[float]]) -> int:
    """Infer and validate the exact vector dimension from generated embeddings."""
    if not embeddings:
        raise InvalidVectorDimensionError(
            "Cannot infer embedding dimension from an empty embedding list."
        )
    dim = len(embeddings[0])
    if dim <= 0:
        raise InvalidVectorDimensionError(
            "Embedding vectors must contain at least one numeric component."
        )
    for idx, vec in enumerate(embeddings):
        if len(vec) != dim:
            raise InvalidVectorDimensionError(
                f"Inconsistent embedding dimension at index {idx}: "
                f"expected {dim}, got {len(vec)}."
            )
    return dim


def get_qdrant_client(storage_path: str | Path | None = None) -> QdrantClient:
    """Return the shared singleton QdrantClient for this FastAPI process."""
    global _qdrant_client, _active_target_key

    settings = get_settings()
    if settings.qdrant_mode == "remote" and storage_path is None:
        target_key = f"remote:{settings.qdrant_url}"
    else:
        resolved = _resolve_storage_path(storage_path)
        target_key = f"local:{resolved}"

    with _client_lock:
        if _qdrant_client is not None:
            if _active_target_key == target_key:
                return _qdrant_client
            raise QdrantServiceError(
                f"Qdrant singleton is already open for '{_active_target_key}'. "
                f"Call close_qdrant_client() before opening '{target_key}'."
            )

        try:
            if target_key.startswith("remote:"):
                logger.info("Connecting to remote Qdrant at '%s'", settings.qdrant_url)
                _qdrant_client = QdrantClient(
                    url=settings.qdrant_url,
                    api_key=settings.qdrant_api_key or None,
                    timeout=30.0,
                )
            else:
                local_path = Path(target_key.removeprefix("local:"))
                local_path.mkdir(parents=True, exist_ok=True)
                logger.info("Initializing embedded local Qdrant at '%s'", local_path)
                _qdrant_client = QdrantClient(path=str(local_path))

            _active_target_key = target_key
            return _qdrant_client
        except Exception as exc:
            logger.exception("Failed to initialize Qdrant client (%s)", target_key)
            raise QdrantServiceError(
                f"Failed to initialize Qdrant client: {exc}"
            ) from exc


def init_qdrant(storage_path: str | Path | None = None) -> dict[str, Any]:
    """Initialize Qdrant (local or remote) and return safe status metadata."""
    settings = get_settings()
    client = get_qdrant_client(storage_path=storage_path)
    try:
        collections = [c.name for c in client.get_collections().collections]
        mode = "remote" if (_active_target_key or "").startswith("remote:") else "embedded_local"
        storage_display = (
            settings.qdrant_url
            if mode == "remote"
            else str(_resolve_storage_path(storage_path))
        )
        return {
            "mode": mode,
            "storage_path": storage_display,
            "collections": collections,
        }
    except Exception as exc:
        logger.exception("Qdrant readiness check failed")
        raise QdrantServiceError(f"Qdrant readiness check failed: {exc}") from exc


def close_qdrant_client() -> None:
    """Close the singleton QdrantClient cleanly and release local locks."""
    global _qdrant_client, _active_target_key

    with _client_lock:
        if _qdrant_client is None:
            return
        try:
            _qdrant_client.close()
            logger.info("Closed Qdrant client (%s)", _active_target_key)
        except Exception as exc:  # pragma: no cover
            logger.warning("Error while closing Qdrant client: %s", exc)
        finally:
            _qdrant_client = None
            _active_target_key = None


def collection_exists(collection_name: str | None = None) -> bool:
    name = _resolve_collection_name(collection_name)
    client = get_qdrant_client()
    try:
        return bool(client.collection_exists(collection_name=name))
    except Exception as exc:
        raise QdrantServiceError(
            f"Failed checking existence of collection '{name}': {exc}"
        ) from exc


def _extract_vector_size(collection_info: Any) -> int | None:
    vectors_cfg = getattr(
        getattr(getattr(collection_info, "config", None), "params", None),
        "vectors",
        None,
    )
    if vectors_cfg is None:
        return None
    if hasattr(vectors_cfg, "size"):
        return int(vectors_cfg.size)
    if isinstance(vectors_cfg, Mapping) and vectors_cfg:
        first = next(iter(vectors_cfg.values()))
        if hasattr(first, "size"):
            return int(first.size)
    return None


def create_collection(
    vector_size: int,
    collection_name: str | None = None,
    distance: qmodels.Distance = qmodels.Distance.COSINE,
) -> bool:
    """Idempotently create a collection with the exact embedding dimension."""
    if not isinstance(vector_size, int) or isinstance(vector_size, bool) or vector_size <= 0:
        raise InvalidVectorDimensionError(
            "vector_size must be a positive integer derived from the actual "
            f"embedding output (got {vector_size!r})."
        )

    name = _resolve_collection_name(collection_name)
    client = get_qdrant_client()

    if client.collection_exists(collection_name=name):
        existing_size = _extract_vector_size(client.get_collection(collection_name=name))
        if existing_size is not None and existing_size != vector_size:
            raise InvalidVectorDimensionError(
                f"Collection '{name}' already exists with vector size {existing_size}, "
                f"which does not match incoming embedding size {vector_size}."
            )
        return False

    try:
        client.create_collection(
            collection_name=name,
            vectors_config=qmodels.VectorParams(size=vector_size, distance=distance),
        )
        logger.info(
            "Created Qdrant collection '%s' (vector_size=%d, distance=%s)",
            name,
            vector_size,
            distance.value if hasattr(distance, "value") else distance,
        )
        return True
    except Exception as exc:
        raise QdrantServiceError(f"Failed creating collection '{name}': {exc}") from exc


def upsert_vectors(
    records: Sequence[Mapping[str, Any]],
    collection_name: str | None = None,
    auto_create: bool = True,
) -> int:
    """Insert or update vectors and metadata payloads into Qdrant."""
    if not records:
        return 0

    vectors = [r["vector"] for r in records]
    vector_size = infer_embedding_dimension(vectors)
    name = _resolve_collection_name(collection_name)
    client = get_qdrant_client()

    if not client.collection_exists(collection_name=name):
        if not auto_create:
            raise CollectionNotFoundError(
                f"Collection '{name}' does not exist."
            )
        create_collection(vector_size=vector_size, collection_name=name)
    else:
        existing_size = _extract_vector_size(client.get_collection(collection_name=name))
        if existing_size is not None and existing_size != vector_size:
            raise InvalidVectorDimensionError(
                f"Incoming vector size {vector_size} does not match collection "
                f"'{name}' vector size {existing_size}."
            )

    points: list[qmodels.PointStruct] = []
    for item in records:
        raw_id = item.get("id")
        point_id = _normalize_point_id(raw_id)
        payload = dict(item.get("payload") or {})
        if raw_id is not None and not isinstance(raw_id, int):
            try:
                uuid.UUID(str(raw_id))
            except ValueError:
                payload.setdefault("record_id", str(raw_id))

        points.append(
            qmodels.PointStruct(
                id=point_id,
                vector=list(item["vector"]),
                payload=payload,
            )
        )

    try:
        client.upsert(collection_name=name, points=points, wait=True)
        return len(points)
    except Exception as exc:
        raise QdrantServiceError(
            f"Failed upserting vectors into collection '{name}': {exc}"
        ) from exc


def search_similar(
    query_vector: Sequence[float],
    limit: int = 5,
    collection_name: str | None = None,
    document_id: str | None = None,
    document_ids: Sequence[str] | None = None,
    score_threshold: float | None = None,
) -> list[dict[str, Any]]:
    """Run cosine similarity search against Qdrant and return scored hits."""
    if not query_vector:
        raise InvalidVectorDimensionError("query_vector must not be empty.")
    if limit <= 0:
        raise ValueError("limit must be a positive integer.")

    name = _resolve_collection_name(collection_name)
    client = get_qdrant_client()

    if not client.collection_exists(collection_name=name):
        raise CollectionNotFoundError(f"Collection '{name}' does not exist.")

    expected_size = _extract_vector_size(client.get_collection(collection_name=name))
    if expected_size is not None and len(query_vector) != expected_size:
        raise InvalidVectorDimensionError(
            f"Query vector dimension {len(query_vector)} does not match collection "
            f"'{name}' dimension {expected_size}."
        )

    must_conditions: list[qmodels.Condition] = []
    if document_id:
        must_conditions.append(
            qmodels.FieldCondition(
                key="document_id",
                match=qmodels.MatchValue(value=document_id),
            )
        )
    elif document_ids:
        must_conditions.append(
            qmodels.FieldCondition(
                key="document_id",
                match=qmodels.MatchAny(any=list(document_ids)),
            )
        )

    query_filter = qmodels.Filter(must=must_conditions) if must_conditions else None

    try:
        response = client.query_points(
            collection_name=name,
            query=list(query_vector),
            query_filter=query_filter,
            limit=limit,
            score_threshold=score_threshold,
            with_payload=True,
        )
        return [
            {
                "id": str(point.id),
                "score": float(point.score),
                "payload": dict(point.payload or {}),
            }
            for point in response.points
        ]
    except Exception as exc:
        raise QdrantServiceError(
            f"Similarity search failed on collection '{name}': {exc}"
        ) from exc


def delete_document_vectors(
    document_id: str,
    collection_name: str | None = None,
) -> bool:
    """Safely delete all vectors belonging to ``document_id``."""
    if not document_id or not document_id.strip():
        raise ValueError("document_id must be a non-empty string.")

    name = _resolve_collection_name(collection_name)
    client = get_qdrant_client()

    if not client.collection_exists(collection_name=name):
        raise CollectionNotFoundError(f"Collection '{name}' does not exist.")

    doc_filter = qmodels.Filter(
        must=[
            qmodels.FieldCondition(
                key="document_id",
                match=qmodels.MatchValue(value=document_id.strip()),
            )
        ]
    )
    try:
        client.delete(
            collection_name=name,
            points_selector=qmodels.FilterSelector(filter=doc_filter),
            wait=True,
        )
        return True
    except Exception as exc:
        raise QdrantServiceError(
            f"Failed deleting vectors for document '{document_id}': {exc}"
        ) from exc


def get_collection_info(collection_name: str | None = None) -> dict[str, Any]:
    name = _resolve_collection_name(collection_name)
    client = get_qdrant_client()

    if not client.collection_exists(collection_name=name):
        raise CollectionNotFoundError(f"Collection '{name}' does not exist.")

    try:
        info = client.get_collection(collection_name=name)
        vectors_cfg = getattr(
            getattr(getattr(info, "config", None), "params", None),
            "vectors",
            None,
        )
        distance = None
        if vectors_cfg is not None and hasattr(vectors_cfg, "distance"):
            distance = (
                vectors_cfg.distance.value
                if hasattr(vectors_cfg.distance, "value")
                else str(vectors_cfg.distance)
            )
        status = info.status.value if hasattr(info.status, "value") else str(info.status)
        mode = "remote" if (_active_target_key or "").startswith("remote:") else "embedded_local"
        return {
            "name": name,
            "exists": True,
            "mode": mode,
            "status": status,
            "points_count": int(getattr(info, "points_count", 0) or 0),
            "indexed_vectors_count": int(
                getattr(info, "indexed_vectors_count", 0) or 0
            ),
            "vector_size": _extract_vector_size(info),
            "distance": distance,
        }
    except Exception as exc:
        raise QdrantServiceError(
            f"Failed retrieving info for collection '{name}': {exc}"
        ) from exc

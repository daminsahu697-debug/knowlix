"""Repository interface decoupling RAG services from the vector database engine.

Supports:
- ``VECTOR_BACKEND=sqlite`` (default locally): SQLite + NumPy cosine similarity.
- ``VECTOR_BACKEND=supabase`` (recommended on Render): PostgreSQL + pgvector over HTTPS.
- ``VECTOR_BACKEND=qdrant`` (optional): embedded local or remote Qdrant Cloud.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from config import get_settings
from database.qdrant_client import (
    collection_exists,
    create_collection,
    delete_document_vectors,
    get_collection_info,
    init_qdrant,
    search_similar,
    upsert_vectors,
)
from database.sqlite_vector_store import (
    init_sqlite_vector_store,
    sqlite_collection_exists,
    sqlite_create_collection,
    sqlite_delete_document_vectors,
    sqlite_get_collection_info,
    sqlite_search_similar,
    sqlite_upsert_vectors,
)
from database.supabase_store import (
    init_supabase_vector_store,
    supabase_collection_exists,
    supabase_create_collection,
    supabase_delete_document_vectors,
    supabase_get_collection_info,
    supabase_search_similar,
    supabase_upsert_vectors,
)


def _backend() -> str:
    return get_settings().vector_backend


class VectorRepository:
    """Unified adapter over SQLite+NumPy, Supabase pgvector, and Qdrant."""

    def __init__(self, collection_name: str | None = None):
        self.collection_name = collection_name

    def init(self) -> dict[str, Any]:
        backend = _backend()
        if backend == "supabase":
            return init_supabase_vector_store()
        if backend == "sqlite":
            return init_sqlite_vector_store()
        return init_qdrant()

    def exists(self) -> bool:
        backend = _backend()
        if backend == "supabase":
            return supabase_collection_exists(self.collection_name)
        if backend == "sqlite":
            return sqlite_collection_exists(self.collection_name)
        return collection_exists(self.collection_name)

    def ensure_collection(self, vector_size: int) -> bool:
        backend = _backend()
        if backend == "supabase":
            return supabase_create_collection(
                vector_size=vector_size, collection_name=self.collection_name
            )
        if backend == "sqlite":
            return sqlite_create_collection(
                vector_size=vector_size, collection_name=self.collection_name
            )
        return create_collection(
            vector_size=vector_size, collection_name=self.collection_name
        )

    def upsert(
        self,
        records: Sequence[Mapping[str, Any]],
        *,
        auto_create: bool = True,
    ) -> int:
        backend = _backend()
        if backend == "supabase":
            return supabase_upsert_vectors(
                records, collection_name=self.collection_name, auto_create=auto_create
            )
        if backend == "sqlite":
            return sqlite_upsert_vectors(
                records, collection_name=self.collection_name, auto_create=auto_create
            )
        return upsert_vectors(
            records, collection_name=self.collection_name, auto_create=auto_create
        )

    def search(
        self,
        query_vector: Sequence[float],
        *,
        limit: int = 5,
        document_id: str | None = None,
        document_ids: Sequence[str] | None = None,
        score_threshold: float | None = None,
    ) -> list[dict[str, Any]]:
        backend = _backend()
        if backend == "supabase":
            return supabase_search_similar(
                query_vector=query_vector,
                limit=limit,
                collection_name=self.collection_name,
                document_id=document_id,
                document_ids=document_ids,
                score_threshold=score_threshold,
            )
        if backend == "sqlite":
            return sqlite_search_similar(
                query_vector=query_vector,
                limit=limit,
                collection_name=self.collection_name,
                document_id=document_id,
                document_ids=document_ids,
                score_threshold=score_threshold,
            )
        return search_similar(
            query_vector=query_vector,
            limit=limit,
            collection_name=self.collection_name,
            document_id=document_id,
            document_ids=document_ids,
            score_threshold=score_threshold,
        )

    def delete_document(self, document_id: str) -> bool:
        backend = _backend()
        if backend == "supabase":
            return supabase_delete_document_vectors(
                document_id=document_id, collection_name=self.collection_name
            )
        if backend == "sqlite":
            return sqlite_delete_document_vectors(
                document_id=document_id, collection_name=self.collection_name
            )
        return delete_document_vectors(
            document_id=document_id, collection_name=self.collection_name
        )

    def info(self) -> dict[str, Any]:
        backend = _backend()
        if backend == "supabase":
            return supabase_get_collection_info(self.collection_name)
        if backend == "sqlite":
            return sqlite_get_collection_info(self.collection_name)
        return get_collection_info(self.collection_name)


def get_vector_repository(collection_name: str | None = None) -> VectorRepository:
    return VectorRepository(collection_name=collection_name)

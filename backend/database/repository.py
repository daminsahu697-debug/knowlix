"""Repository interface decoupling RAG services from the vector database engine.

Supports:
- ``VECTOR_BACKEND=sqlite`` (default): embedded SQLite + NumPy cosine search.
  Zero Docker, zero Qdrant Cloud, zero external accounts required.
- ``VECTOR_BACKEND=qdrant``: embedded local or remote Qdrant Cloud.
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


def _use_sqlite() -> bool:
    return get_settings().vector_backend == "sqlite"


class VectorRepository:
    """Unified adapter over SQLite+NumPy (default) and Qdrant vector storage."""

    def __init__(self, collection_name: str | None = None):
        self.collection_name = collection_name

    def init(self) -> dict[str, Any]:
        return init_sqlite_vector_store() if _use_sqlite() else init_qdrant()

    def exists(self) -> bool:
        return (
            sqlite_collection_exists(self.collection_name)
            if _use_sqlite()
            else collection_exists(self.collection_name)
        )

    def ensure_collection(self, vector_size: int) -> bool:
        return (
            sqlite_create_collection(
                vector_size=vector_size,
                collection_name=self.collection_name,
            )
            if _use_sqlite()
            else create_collection(
                vector_size=vector_size,
                collection_name=self.collection_name,
            )
        )

    def upsert(
        self,
        records: Sequence[Mapping[str, Any]],
        *,
        auto_create: bool = True,
    ) -> int:
        return (
            sqlite_upsert_vectors(
                records,
                collection_name=self.collection_name,
                auto_create=auto_create,
            )
            if _use_sqlite()
            else upsert_vectors(
                records,
                collection_name=self.collection_name,
                auto_create=auto_create,
            )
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
        return (
            sqlite_search_similar(
                query_vector=query_vector,
                limit=limit,
                collection_name=self.collection_name,
                document_id=document_id,
                document_ids=document_ids,
                score_threshold=score_threshold,
            )
            if _use_sqlite()
            else search_similar(
                query_vector=query_vector,
                limit=limit,
                collection_name=self.collection_name,
                document_id=document_id,
                document_ids=document_ids,
                score_threshold=score_threshold,
            )
        )

    def delete_document(self, document_id: str) -> bool:
        return (
            sqlite_delete_document_vectors(
                document_id=document_id,
                collection_name=self.collection_name,
            )
            if _use_sqlite()
            else delete_document_vectors(
                document_id=document_id,
                collection_name=self.collection_name,
            )
        )

    def info(self) -> dict[str, Any]:
        return (
            sqlite_get_collection_info(self.collection_name)
            if _use_sqlite()
            else get_collection_info(self.collection_name)
        )


def get_vector_repository(collection_name: str | None = None) -> VectorRepository:
    return VectorRepository(collection_name=collection_name)

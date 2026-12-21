"""Repository interface decoupling RAG services from Qdrant client details.

Allows seamlessly swapping embedded local Qdrant for Qdrant Cloud or another
vector store without modifying ingestion, retrieval, or route code.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from database.qdrant_client import (
    collection_exists,
    create_collection,
    delete_document_vectors,
    get_collection_info,
    init_qdrant,
    search_similar,
    upsert_vectors,
)


class VectorRepository:
    """Thin abstraction over Qdrant vector storage operations."""

    def __init__(self, collection_name: str | None = None):
        self.collection_name = collection_name

    def init(self) -> dict[str, Any]:
        return init_qdrant()

    def exists(self) -> bool:
        return collection_exists(self.collection_name)

    def ensure_collection(self, vector_size: int) -> bool:
        return create_collection(
            vector_size=vector_size,
            collection_name=self.collection_name,
        )

    def upsert(
        self,
        records: Sequence[Mapping[str, Any]],
        *,
        auto_create: bool = True,
    ) -> int:
        return upsert_vectors(
            records,
            collection_name=self.collection_name,
            auto_create=auto_create,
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
        return search_similar(
            query_vector=query_vector,
            limit=limit,
            collection_name=self.collection_name,
            document_id=document_id,
            document_ids=document_ids,
            score_threshold=score_threshold,
        )

    def delete_document(self, document_id: str) -> bool:
        return delete_document_vectors(
            document_id=document_id,
            collection_name=self.collection_name,
        )

    def info(self) -> dict[str, Any]:
        return get_collection_info(self.collection_name)


def get_vector_repository(collection_name: str | None = None) -> VectorRepository:
    return VectorRepository(collection_name=collection_name)

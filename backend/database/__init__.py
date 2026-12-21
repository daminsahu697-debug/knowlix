"""Embedded local Qdrant vector database package for KNOWLIX."""

from database.qdrant_client import (
    CollectionNotFoundError,
    InvalidVectorDimensionError,
    QdrantServiceError,
    close_qdrant_client,
    collection_exists,
    create_collection,
    delete_document_vectors,
    get_collection_info,
    get_qdrant_client,
    infer_embedding_dimension,
    init_qdrant,
    search_similar,
    upsert_vectors,
)

__all__ = [
    "CollectionNotFoundError",
    "InvalidVectorDimensionError",
    "QdrantServiceError",
    "close_qdrant_client",
    "collection_exists",
    "create_collection",
    "delete_document_vectors",
    "get_collection_info",
    "get_qdrant_client",
    "infer_embedding_dimension",
    "init_qdrant",
    "search_similar",
    "upsert_vectors",
]

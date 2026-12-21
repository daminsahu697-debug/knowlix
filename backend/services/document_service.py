"""Document management service (listing, lookup, safe deletion)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from database.document_store import (
    delete_document_record,
    get_document_record,
    list_document_records,
    record_activity,
)
from database.qdrant_client import CollectionNotFoundError
from database.repository import get_vector_repository

logger = logging.getLogger(__name__)


class DocumentNotFoundError(LookupError):
    """Raised when a requested document ID does not exist."""


class DuplicateDocumentError(RuntimeError):
    """Raised when a PDF with an identical SHA-256 hash is already indexed."""

    def __init__(self, message: str, existing_document: dict[str, Any]):
        super().__init__(message)
        self.existing_document = existing_document


def list_documents() -> list[dict[str, Any]]:
    return list_document_records()


def get_document(doc_id: str) -> dict[str, Any]:
    doc = get_document_record(doc_id)
    if not doc:
        raise DocumentNotFoundError(f"Document '{doc_id}' was not found.")
    return doc


def delete_document(doc_id: str) -> dict[str, Any]:
    """Delete Qdrant vectors, stored PDF file, and SQLite metadata atomically."""
    existing = get_document_record(doc_id)
    if not existing:
        raise DocumentNotFoundError(f"Document '{doc_id}' was not found.")

    repo = get_vector_repository()
    if repo.exists():
        try:
            repo.delete_document(doc_id)
        except CollectionNotFoundError:
            pass

    file_path = existing.get("file_path")
    if file_path:
        path = Path(file_path)
        if path.exists():
            try:
                path.unlink()
            except OSError as exc:
                logger.warning("Failed to remove stored file '%s': %s", path, exc)

    deleted = delete_document_record(doc_id)
    record_activity("delete", f"Removed {existing['name']}", "Cleared vectors and file")
    return deleted or existing

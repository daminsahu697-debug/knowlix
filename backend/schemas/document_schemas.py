"""Pydantic schemas for PDF document records and ingestion metadata."""

from __future__ import annotations

from pydantic import BaseModel


class DocumentOut(BaseModel):
    id: str
    name: str
    file_hash: str | None = None
    size_bytes: int
    page_count: int | None = None
    extracted_chars: int = 0
    chunk_count: int = 0
    embedded_chunks: int = 0
    processing_duration_ms: int | None = None
    embedding_model: str | None = None
    vector_size: int | None = None
    status: str
    error_message: str | None = None
    uploaded_at: str


class DeleteDocumentOut(BaseModel):
    deleted: bool
    id: str
    name: str

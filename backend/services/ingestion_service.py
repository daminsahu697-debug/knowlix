"""End-to-end PDF ingestion pipeline.

PDF Upload -> Validation & SHA-256 dedup -> PyMuPDF page extraction ->
Text cleaning -> LangChain chunking -> Gemini RETRIEVAL_DOCUMENT embeddings ->
Qdrant vector storage -> SQLite metadata with real ingestion metrics.
"""

from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any

import pymupdf

from config import get_settings
from database.document_store import (
    create_document_record,
    find_document_by_hash,
    get_document_record,
    record_activity,
    update_document_record,
)
from database.qdrant_client import infer_embedding_dimension
from database.repository import get_vector_repository
from services.chunking_service import PageText, chunk_pages
from services.document_service import DuplicateDocumentError
from services.embedding_service import embed_documents
from utils.file_validation import validate_pdf_upload
from utils.text_cleaning import clean_pdf_page_text

logger = logging.getLogger(__name__)


class PdfProcessingError(RuntimeError):
    """Raised when a PDF is corrupted, empty, or scanned without extractable text."""


def extract_pdf_pages(file_path) -> tuple[int, list[PageText], int]:
    """Extract and clean text page-by-page using PyMuPDF."""
    try:
        pdf = pymupdf.open(str(file_path))
    except Exception as exc:
        raise PdfProcessingError(f"Could not open PDF document: {exc}") from exc

    try:
        total_pages = pdf.page_count
        if total_pages == 0:
            raise PdfProcessingError("The uploaded PDF contains 0 pages.")

        extracted: list[PageText] = []
        total_chars = 0
        for zero_idx in range(total_pages):
            page = pdf.load_page(zero_idx)
            cleaned = clean_pdf_page_text(page.get_text("text") or "")
            if cleaned:
                total_chars += len(cleaned)
                extracted.append(PageText(page_number=zero_idx + 1, text=cleaned))

        if not extracted or total_chars == 0:
            raise PdfProcessingError(
                "No extractable text was found in this PDF. "
                "Scanned or image-only PDFs require OCR before indexing."
            )
        return total_pages, extracted, total_chars
    finally:
        pdf.close()


def ingest_pdf(filename: str, file_bytes: bytes) -> dict[str, Any]:
    """Validate, parse, chunk, embed, and index a PDF into Qdrant."""
    started = time.perf_counter()
    settings = get_settings()

    safe_name, file_hash = validate_pdf_upload(
        filename,
        file_bytes,
        max_size_mb=settings.max_upload_size_mb,
    )

    duplicate = find_document_by_hash(file_hash)
    if duplicate is not None:
        raise DuplicateDocumentError(
            f"Duplicate upload detected: '{duplicate['name']}' is already indexed with identical content.",
            existing_document=duplicate,
        )

    doc_id = f"doc_{uuid.uuid4().hex[:10]}"
    upload_dir = settings.upload_path
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_path = upload_dir / f"{doc_id}_{safe_name}"
    stored_path.write_bytes(file_bytes)

    create_document_record(
        doc_id=doc_id,
        name=safe_name,
        file_path=str(stored_path),
        file_hash=file_hash,
        size_bytes=len(file_bytes),
        status="processing",
    )

    upload_timestamp = datetime.now(timezone.utc).isoformat()
    try:
        total_pages, pages, extracted_chars = extract_pdf_pages(stored_path)
        chunks = chunk_pages(pages, document_id=doc_id)
        if not chunks:
            raise PdfProcessingError("Document produced 0 text chunks after splitting.")

        texts = [c.text for c in chunks]
        vectors, embedding_model = embed_documents(texts)
        vector_size = infer_embedding_dimension(vectors)

        records = [
            {
                "id": chunk.chunk_id,
                "vector": vector,
                "payload": {
                    "document_id": doc_id,
                    "filename": safe_name,
                    "document_name": safe_name,
                    "page_number": chunk.page_number,
                    "chunk_id": chunk.chunk_id,
                    "chunk_text": chunk.text,
                    "text": chunk.text,
                    "upload_timestamp": upload_timestamp,
                },
            }
            for chunk, vector in zip(chunks, vectors)
        ]

        repo = get_vector_repository()
        repo.upsert(records, auto_create=True)

        duration_ms = int((time.perf_counter() - started) * 1000)
        updated = update_document_record(
            doc_id,
            page_count=total_pages,
            extracted_chars=extracted_chars,
            chunk_count=len(chunks),
            embedded_chunks=len(records),
            processing_duration_ms=duration_ms,
            embedding_model=embedding_model,
            vector_size=vector_size,
            status="indexed",
            error_message="",
        )
        record_activity(
            "upload",
            f"Indexed {safe_name}",
            f"{total_pages} pages · {len(chunks)} chunks · {duration_ms} ms",
        )
        return updated or get_document_record(doc_id)
    except Exception as exc:
        duration_ms = int((time.perf_counter() - started) * 1000)
        logger.warning("Ingestion failed for '%s' (%s): %s", safe_name, doc_id, exc)
        # Clean up stored PDF file so failed ingestions don't leave junk files.
        if stored_path.exists():
            try:
                stored_path.unlink()
            except OSError:
                pass
        update_document_record(
            doc_id,
            processing_duration_ms=duration_ms,
            status="failed",
            error_message=str(exc),
        )
        record_activity("error", f"Failed indexing {safe_name}", str(exc)[:140])
        raise

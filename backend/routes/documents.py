"""Document upload, listing, inspection, and deletion routes."""

from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile

from schemas.document_schemas import DeleteDocumentOut, DocumentOut
from services.document_service import (
    DocumentNotFoundError,
    DuplicateDocumentError,
    delete_document,
    get_document,
    list_documents,
)
from services.gemini_service import GeminiServiceError
from services.ingestion_service import PdfProcessingError, ingest_pdf
from utils.file_validation import FileValidationError

router = APIRouter(tags=["documents"])


@router.get("/api/v1/documents", response_model=list[DocumentOut])
@router.get("/api/documents", response_model=list[DocumentOut], include_in_schema=False)
async def list_documents_endpoint() -> list[dict]:
    """List all uploaded research paper metadata records."""
    return list_documents()


@router.get("/api/v1/documents/{document_id}", response_model=DocumentOut)
@router.get("/api/documents/{document_id}", response_model=DocumentOut, include_in_schema=False)
async def get_document_endpoint(document_id: str) -> dict:
    """Retrieve metadata and ingestion statistics for a single document."""
    try:
        return get_document(document_id)
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/v1/documents/upload", response_model=DocumentOut, status_code=201)
@router.post("/api/documents/upload", response_model=DocumentOut, status_code=201, include_in_schema=False)
async def upload_document_endpoint(file: UploadFile = File(...)) -> dict:
    """Validate, parse (PyMuPDF), chunk (LangChain), embed (Gemini), and index (Qdrant)."""
    file_bytes = await file.read()
    try:
        return ingest_pdf(filename=file.filename or "document.pdf", file_bytes=file_bytes)
    except FileValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except DuplicateDocumentError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PdfProcessingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Document ingestion failed: {exc}") from exc


@router.delete("/api/v1/documents/{document_id}", response_model=DeleteDocumentOut)
@router.delete("/api/documents/{document_id}", response_model=DeleteDocumentOut, include_in_schema=False)
async def delete_document_endpoint(document_id: str) -> dict:
    """Delete a document's Qdrant vectors, stored PDF file, and SQLite metadata."""
    try:
        deleted = delete_document(document_id)
        return {"deleted": True, "id": deleted["id"], "name": deleted["name"]}
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed deleting document: {exc}") from exc

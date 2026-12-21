"""File validation, safe naming, and SHA-256 hashing utilities for PDF uploads."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

PDF_MAGIC_PREFIX = b"%PDF-"


class FileValidationError(ValueError):
    """Raised when an uploaded file fails extension, size, or content checks."""


def sanitize_filename(filename: str) -> str:
    """Strip directory traversal and unsafe characters while preserving .pdf."""
    base = Path(filename or "document.pdf").name
    cleaned = re.sub(r"[^A-Za-z0-9._ -]+", "_", base).strip()
    cleaned = cleaned.lstrip(".")
    if not cleaned:
        cleaned = "document.pdf"
    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned}.pdf"
    return cleaned[:160]


def compute_sha256(data: bytes) -> str:
    """Return lowercase SHA-256 hex digest for duplicate upload detection."""
    return hashlib.sha256(data).hexdigest()


def validate_pdf_upload(
    filename: str,
    file_bytes: bytes,
    *,
    max_size_mb: int = 20,
) -> tuple[str, str]:
    """Validate uploaded PDF extension, magic bytes, and size.

    Returns ``(safe_filename, sha256_hash)``.
    """
    if not filename or not filename.lower().endswith(".pdf"):
        raise FileValidationError("Only PDF files (.pdf) are allowed.")

    if not file_bytes:
        raise FileValidationError("The uploaded PDF file is empty.")

    max_bytes = max_size_mb * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise FileValidationError(
            f"File size exceeds the maximum allowed limit of {max_size_mb} MB."
        )

    # Check actual PDF signature within the first 1024 bytes per PDF spec.
    if PDF_MAGIC_PREFIX not in file_bytes[:1024]:
        raise FileValidationError(
            "Invalid file content: file does not start with a valid PDF header (%PDF-)."
        )

    return sanitize_filename(filename), compute_sha256(file_bytes)

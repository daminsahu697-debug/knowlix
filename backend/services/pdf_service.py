"""PDF parsing and LangChain chunking service using PyMuPDF."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from langchain_text_splitters import RecursiveCharacterTextSplitter

logger = logging.getLogger(__name__)


class PdfProcessingError(RuntimeError):
    """Raised when a PDF cannot be parsed or contains no extractable text."""


@dataclass(frozen=True)
class DocumentChunk:
    """Single text chunk attributed to a specific PDF page."""

    chunk_index: int
    page_number: int
    text: str


@dataclass(frozen=True)
class ParsedPdf:
    """Result of extracting and chunking a PDF file."""

    page_count: int
    chunks: list[DocumentChunk]


def extract_and_chunk_pdf(
    pdf_path: Path,
    *,
    chunk_size: int = 1000,
    chunk_overlap: int = 180,
) -> ParsedPdf:
    """Extract text page-by-page with PyMuPDF and split using LangChain.

    Each chunk retains its 1-indexed ``page_number`` so downstream RAG answers,
    semantic search, and comparison outputs cite exact source pages.
    """
    if not pdf_path.exists():
        raise PdfProcessingError(f"PDF file not found at '{pdf_path}'.")

    try:
        doc = pymupdf.open(str(pdf_path))
    except Exception as exc:
        logger.exception("PyMuPDF failed to open '%s'", pdf_path)
        raise PdfProcessingError(f"Could not read PDF file: {exc}") from exc

    try:
        page_count = doc.page_count
        if page_count == 0:
            raise PdfProcessingError("The uploaded PDF contains 0 pages.")

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
            length_function=len,
        )

        chunks: list[DocumentChunk] = []
        chunk_idx = 0

        for zero_based_idx in range(page_count):
            page = doc.load_page(zero_based_idx)
            raw_text = page.get_text("text") or ""
            cleaned = "\n".join(
                line.strip() for line in raw_text.splitlines() if line.strip()
            ).strip()
            if not cleaned:
                continue

            page_number = zero_based_idx + 1
            for piece in splitter.split_text(cleaned):
                piece_stripped = piece.strip()
                if not piece_stripped:
                    continue
                chunks.append(
                    DocumentChunk(
                        chunk_index=chunk_idx,
                        page_number=page_number,
                        text=piece_stripped,
                    )
                )
                chunk_idx += 1

        if not chunks:
            raise PdfProcessingError(
                "No extractable text was found in this PDF. "
                "Scanned image-only PDFs require OCR before indexing."
            )

        logger.info(
            "Parsed PDF '%s': %d page(s), %d chunk(s)",
            pdf_path.name,
            page_count,
            len(chunks),
        )
        return ParsedPdf(page_count=page_count, chunks=chunks)
    finally:
        doc.close()

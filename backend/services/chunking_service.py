"""Configurable LangChain recursive character chunking preserving page mapping."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import get_settings


@dataclass(frozen=True)
class PageText:
    page_number: int
    text: str


@dataclass(frozen=True)
class TextChunk:
    chunk_index: int
    chunk_id: str
    page_number: int
    text: str


def chunk_pages(
    pages: Sequence[PageText],
    *,
    document_id: str,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[TextChunk]:
    """Split page-attributed text into overlapping chunks without losing page_number."""
    settings = get_settings()
    size = chunk_size if chunk_size is not None else settings.chunk_size
    overlap = chunk_overlap if chunk_overlap is not None else settings.chunk_overlap

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=size,
        chunk_overlap=overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
        length_function=len,
    )

    chunks: list[TextChunk] = []
    idx = 0
    for page in pages:
        if not page.text.strip():
            continue
        for piece in splitter.split_text(page.text):
            cleaned = piece.strip()
            if not cleaned:
                continue
            chunks.append(
                TextChunk(
                    chunk_index=idx,
                    chunk_id=f"{document_id}_chunk_{idx}",
                    page_number=page.page_number,
                    text=cleaned,
                )
            )
            idx += 1
    return chunks

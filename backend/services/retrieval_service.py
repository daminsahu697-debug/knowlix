"""Semantic retrieval service over VectorRepository + Gemini query embeddings."""

from __future__ import annotations

from typing import Any

from config import get_settings
from database.document_store import list_document_records
from database.repository import get_vector_repository
from services.embedding_service import embed_query


def format_hits(raw_hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize Qdrant hits into structured KNOWLIX source citations."""
    docs_by_id = {d["id"]: d["name"] for d in list_document_records()}
    formatted: list[dict[str, Any]] = []
    for idx, hit in enumerate(raw_hits, start=1):
        payload = hit.get("payload") or {}
        doc_id = str(payload.get("document_id", ""))
        chunk_text = str(payload.get("chunk_text") or payload.get("text") or "")
        filename = str(
            payload.get("filename")
            or payload.get("document_name")
            or docs_by_id.get(doc_id)
            or "Unknown document"
        )
        formatted.append(
            {
                "source_index": idx,
                "chunk_id": str(payload.get("chunk_id") or payload.get("record_id") or hit["id"]),
                "document_id": doc_id,
                "document_name": filename,
                "filename": filename,
                "page_number": payload.get("page_number"),
                "score": float(hit.get("score", 0.0)),
                "passage": chunk_text,
            }
        )
    return formatted


def build_context_block(citations: list[dict[str, Any]]) -> str:
    """Format retrieved chunks with strict backend source identifiers for prompting."""
    blocks: list[str] = []
    for c in citations:
        idx = c.get("source_index", 0)
        page_label = f"p. {c['page_number']}" if c.get("page_number") else "p. N/A"
        blocks.append(
            f"[Source {idx}, {page_label}] (document={c['document_name']}, chunk_id={c['chunk_id']})\n{c['passage']}"
        )
    return "\n\n".join(blocks)


def retrieve_relevant_chunks(
    query: str,
    *,
    document_ids: list[str] | None = None,
    document_id: str | None = None,
    top_k: int | None = None,
    score_threshold: float | None = None,
) -> list[dict[str, Any]]:
    """Embed query with RETRIEVAL_QUERY and search Qdrant."""
    settings = get_settings()
    repo = get_vector_repository()
    if not repo.exists():
        return []
    info = repo.info()
    if info.get("points_count", 0) == 0:
        return []

    k = top_k if top_k is not None else settings.rag_top_k
    threshold = (
        score_threshold if score_threshold is not None else settings.rag_score_threshold
    )

    query_vec, _model = embed_query(query)
    hits = repo.search(
        query_vector=query_vec,
        limit=k,
        document_id=document_id,
        document_ids=document_ids if document_ids else None,
        score_threshold=threshold,
    )
    return format_hits(hits)

"""Gemini embedding service with explicit retrieval task types.

Uses the official ``google-genai`` SDK against ``gemini-embedding-001``:
- ``RETRIEVAL_DOCUMENT`` for PDF chunks during ingestion.
- ``RETRIEVAL_QUERY`` for natural-language search and RAG questions.
Never assumes or hardcodes a vector dimension.
"""

from __future__ import annotations

import logging
from typing import Sequence

from google.genai import types as genai_types

from config import get_settings
from database.qdrant_client import infer_embedding_dimension
from services.gemini_service import (
    GeminiServiceError,
    _handle_api_error,
    get_genai_client,
    normalize_model_name,
)

logger = logging.getLogger(__name__)

DEFAULT_BATCH_SIZE = 32


def _embed_batch(
    texts: Sequence[str],
    *,
    task_type: str,
) -> tuple[list[list[float]], str]:
    if not texts:
        return [], get_settings().gemini_embedding_model

    cleaned_texts = [t.strip() for t in texts]
    if any(not t for t in cleaned_texts):
        raise GeminiServiceError("Cannot embed empty text input.")

    settings = get_settings()
    model_name = settings.gemini_embedding_model
    normalized = normalize_model_name(model_name)
    client = get_genai_client()

    vectors: list[list[float]] = []
    try:
        for start in range(0, len(cleaned_texts), DEFAULT_BATCH_SIZE):
            batch = cleaned_texts[start : start + DEFAULT_BATCH_SIZE]
            response = client.models.embed_content(
                model=normalized,
                contents=batch,
                config=genai_types.EmbedContentConfig(task_type=task_type),
            )
            batch_embeddings = [list(e.values) for e in (response.embeddings or [])]
            if len(batch_embeddings) != len(batch):
                raise GeminiServiceError(
                    f"Expected {len(batch)} embeddings, received {len(batch_embeddings)}."
                )
            vectors.extend(batch_embeddings)

        dim = infer_embedding_dimension(vectors)
        logger.info(
            "Embedded %d text(s) with '%s' (task_type=%s, dim=%d)",
            len(vectors),
            model_name,
            task_type,
            dim,
        )
        return vectors, model_name
    except GeminiServiceError:
        raise
    except Exception as exc:
        logger.warning("Gemini embedding failed (%s): %s", model_name, type(exc).__name__)
        raise _handle_api_error(exc, f"embedding ({task_type})", model_name) from exc


def embed_documents(texts: Sequence[str]) -> tuple[list[list[float]], str]:
    """Generate RETRIEVAL_DOCUMENT embeddings for document chunks."""
    return _embed_batch(texts, task_type="RETRIEVAL_DOCUMENT")


def embed_single_text(text: str, *, task_type: str = "RETRIEVAL_DOCUMENT") -> tuple[list[float], str]:
    vectors, model_name = _embed_batch([text], task_type=task_type)
    return vectors[0], model_name


def embed_query(query: str) -> tuple[list[float], str]:
    """Generate a RETRIEVAL_QUERY embedding for a user question or search."""
    return embed_single_text(query, task_type="RETRIEVAL_QUERY")

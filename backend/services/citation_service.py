"""Citation validation and automated answer groundedness verification service.

Validates every inline ``[Source N, p. X]`` citation against the exact chunks
retrieved by the backend. Rejects nonexistent citations and flags answers
explicitly rather than silently trusting LLM-generated citation text.

Note: Automated groundedness assessment is an estimate, NOT proof of factual
correctness.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from prompts import ANSWER_VERIFICATION_SYSTEM_PROMPT
from services.gemini_service import GeminiServiceError, generate_json
from services.retrieval_service import build_context_block

logger = logging.getLogger(__name__)

_CITATION_PATTERN = re.compile(r"\[Source\s+(\d+)(?:,\s*p\.\s*(\d+))?\]")

DISCLAIMER = (
    "Automated groundedness assessment is an estimate based on retrieved excerpts, "
    "not proof of factual correctness."
)


def validate_citations(
    answer: str,
    retrieved_sources: list[dict[str, Any]],
    claimed_indices: list[int] | None = None,
) -> dict[str, Any]:
    """Verify inline citations and claimed source IDs against retrieved chunks."""
    by_index = {int(s["source_index"]): s for s in retrieved_sources}

    invalid_refs: list[str] = []
    valid_indices: set[int] = set()

    for match in _CITATION_PATTERN.finditer(answer):
        idx = int(match.group(1))
        cited_page = int(match.group(2)) if match.group(2) is not None else None
        source = by_index.get(idx)
        if source is None:
            invalid_refs.append(match.group(0))
            continue
        if (
            cited_page is not None
            and source.get("page_number") is not None
            and int(source["page_number"]) != cited_page
        ):
            invalid_refs.append(match.group(0))
            continue
        if not source.get("document_id") or not source.get("chunk_id"):
            invalid_refs.append(match.group(0))
            continue
        valid_indices.add(idx)

    for idx in claimed_indices or []:
        if not isinstance(idx, int) or idx not in by_index:
            invalid_refs.append(f"source_index:{idx}")
        else:
            valid_indices.add(idx)

    validated_sources = [by_index[i] for i in sorted(valid_indices) if i in by_index]
    is_valid = len(invalid_refs) == 0

    return {
        "valid": is_valid,
        "valid_source_indices": sorted(valid_indices),
        "invalid_references": sorted(set(invalid_refs)),
        "validated_sources": validated_sources,
    }


def verify_answer_groundedness(
    *,
    question: str,
    answer: str,
    retrieved_sources: list[dict[str, Any]],
    insufficient_evidence: bool,
    citation_check: dict[str, Any],
) -> dict[str, Any]:
    """Produce a transparent verification status for a generated RAG response."""
    if not citation_check["valid"]:
        return {
            "status": "Citation validation failed",
            "citation_valid": False,
            "invalid_references": citation_check["invalid_references"],
            "unsupported_claims": [],
            "explanation": (
                "One or more cited source references did not match the retrieved "
                "chunks or page numbers."
            ),
            "disclaimer": DISCLAIMER,
        }

    if insufficient_evidence or not retrieved_sources:
        return {
            "status": "Insufficient evidence",
            "citation_valid": True,
            "invalid_references": [],
            "unsupported_claims": [],
            "explanation": "Retrieved excerpts did not provide sufficient evidence to answer.",
            "disclaimer": DISCLAIMER,
        }

    # Automated LLM-assisted groundedness check (strictly conservative estimate).
    try:
        context = build_context_block(retrieved_sources)
        user_prompt = (
            f"Question: {question}\n\n"
            f"Retrieved Context:\n{context}\n\n"
            f"Assistant Answer:\n{answer}"
        )
        verdict, _model = generate_json(ANSWER_VERIFICATION_SYSTEM_PROMPT, user_prompt)
        status = str(verdict.get("status") or "Partially grounded")
        if status not in {"Grounded", "Partially grounded", "Insufficient evidence"}:
            status = "Partially grounded"
        unsupported = verdict.get("unsupported_claims")
        if not isinstance(unsupported, list):
            unsupported = []
        return {
            "status": status,
            "citation_valid": True,
            "invalid_references": [],
            "unsupported_claims": [str(c) for c in unsupported],
            "explanation": str(verdict.get("explanation") or "Verified against retrieved passages."),
            "disclaimer": DISCLAIMER,
        }
    except GeminiServiceError as exc:
        logger.warning("Automated groundedness check skipped due to Gemini error: %s", exc)
        return {
            "status": "Partially grounded",
            "citation_valid": True,
            "invalid_references": [],
            "unsupported_claims": [],
            "explanation": "Citations matched retrieved chunks, but automated claim check was unavailable.",
            "disclaimer": DISCLAIMER,
        }

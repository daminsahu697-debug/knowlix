"""Complete RAG orchestration service tying retrieval, generation, citation
validation, groundedness verification, and AI insights together."""

from __future__ import annotations

import logging
from typing import Any

from config import get_settings
from database.document_store import (
    add_chat_message,
    ensure_chat_session,
    record_activity,
)
from prompts import INSIGHT_SYSTEM_PROMPT, RAG_QA_SYSTEM_PROMPT
from services.citation_service import validate_citations, verify_answer_groundedness
from services.document_service import get_document
from services.gemini_service import generate_json, generate_text
from services.retrieval_service import build_context_block, retrieve_relevant_chunks

logger = logging.getLogger(__name__)


def run_semantic_search(
    query: str,
    *,
    document_ids: list[str] | None = None,
    top_k: int | None = None,
) -> dict[str, Any]:
    cleaned = query.strip()
    if not cleaned:
        raise ValueError("Search query must not be empty.")
    results = retrieve_relevant_chunks(
        cleaned,
        document_ids=document_ids if document_ids else None,
        top_k=top_k,
    )
    return {"query": cleaned, "results": results}


def run_rag_chat(
    *,
    question: str,
    document_ids: list[str] | None = None,
    session_id: str | None = None,
    top_k: int | None = None,
) -> dict[str, Any]:
    """Execute full RAG pipeline with citation validation and groundedness check."""
    cleaned_q = question.strip()
    if not cleaned_q:
        raise ValueError("Question must not be empty.")

    title = cleaned_q[:48] + ("…" if len(cleaned_q) > 48 else "")
    session = ensure_chat_session(
        session_id=session_id,
        title=title,
        selected_doc_ids=document_ids or [],
    )
    add_chat_message(session_id=session["id"], role="user", content=cleaned_q)

    sources = retrieve_relevant_chunks(
        cleaned_q,
        document_ids=document_ids if document_ids else None,
        top_k=top_k,
    )

    if not sources:
        answer = (
            "There is insufficient evidence in your indexed research library to answer "
            "this question. Upload and index relevant PDF documents first."
        )
        insufficient = True
        follow_ups: list[str] = []
        citation_check = {
            "valid": True,
            "valid_source_indices": [],
            "invalid_references": [],
            "validated_sources": [],
        }
        model_used = get_settings().gemini_model
    else:
        context_block = build_context_block(sources)
        user_prompt = (
            f"Retrieved Context Excerpts (use ONLY these):\n{context_block}\n\n"
            f"User Question: {cleaned_q}"
        )
        parsed, model_used = generate_json(RAG_QA_SYSTEM_PROMPT, user_prompt)
        answer = str(parsed.get("answer") or "").strip()
        insufficient = bool(parsed.get("insufficient_evidence", False))
        claimed_indices = (
            parsed.get("cited_source_indices")
            if isinstance(parsed.get("cited_source_indices"), list)
            else []
        )
        raw_follow_ups = parsed.get("follow_up_questions")
        follow_ups = (
            [str(q).strip() for q in raw_follow_ups if str(q).strip()][:3]
            if isinstance(raw_follow_ups, list)
            else []
        )
        if not answer:
            answer = "Insufficient evidence in the retrieved passages to answer this question."
            insufficient = True

        citation_check = validate_citations(answer, sources, claimed_indices)

    verification = verify_answer_groundedness(
        question=cleaned_q,
        answer=answer,
        retrieved_sources=sources,
        insufficient_evidence=insufficient,
        citation_check=citation_check,
    )

    add_chat_message(
        session_id=session["id"],
        role="assistant",
        content=answer,
        citations=sources,
        verification=verification,
        follow_up_questions=follow_ups,
    )
    record_activity(
        "chat",
        f"Asked: {cleaned_q[:60]}",
        f"{verification['status']} · {len(sources)} source(s)",
    )

    return {
        "session_id": session["id"],
        "session_title": session["title"],
        "answer": answer,
        "citations": sources,
        "validated_citations": citation_check["validated_sources"],
        "insufficient_evidence": insufficient,
        "follow_up_questions": follow_ups,
        "verification": verification,
        "model": model_used,
    }


INSIGHT_INSTRUCTIONS: dict[str, tuple[str, str]] = {
    "summary": (
        "abstract introduction objective problem methodology dataset findings results limitations conclusion",
        "Write a concise structured summary covering: Objective, Problem Statement, Methodology, Dataset, Key Findings, Limitations, and Future Directions. Cite pages inline as (p. X).",
    ),
    "findings": (
        "experimental results metrics accuracy improvements key findings contributions evaluation",
        "Extract the key empirical findings and quantitative metrics as bullet points with inline page citations (p. X). Never invent numbers.",
    ),
    "gaps": (
        "limitations future work open questions weaknesses threats to validity constraints",
        "List research gaps, stated limitations, and open questions from the excerpts with page references (p. X).",
    ),
    "followup": (
        "methodology experiments findings limitations future work implications",
        "Generate 5 specific follow-up research questions grounded in this paper's methods, results, or limitations, noting the motivating page (p. X).",
    ),
    "verification": (
        "main claims evidence metrics results conclusions",
        "Verify the provided claim (or the paper's headline claims if none is provided) against the retrieved excerpts. Label each claim as Grounded, Partially grounded, or Insufficient evidence with exact page references (p. X).",
    ),
}


def run_ai_insight(
    *,
    insight_type: str,
    document_id: str,
    claim: str | None = None,
) -> dict[str, Any]:
    doc = get_document(document_id)
    if doc["status"] != "indexed":
        raise ValueError("Document must be indexed before generating insights.")
    if insight_type not in INSIGHT_INSTRUCTIONS:
        raise ValueError(f"Unsupported insight type: {insight_type}")

    query_hint, instruction = INSIGHT_INSTRUCTIONS[insight_type]
    if insight_type == "verification" and claim and claim.strip():
        query_hint = claim.strip()

    citations = retrieve_relevant_chunks(query_hint, document_id=document_id, top_k=8)
    if not citations:
        raise ValueError("No indexed passages found for this document.")

    claim_block = f"\n\nClaim to verify: {claim.strip()}" if claim and claim.strip() else ""
    user_prompt = (
        f"Paper: {doc['name']}\n\n"
        f"Excerpts:\n{build_context_block(citations)}\n\n"
        f"Task: {instruction}{claim_block}"
    )
    content, model_name = generate_text(INSIGHT_SYSTEM_PROMPT, user_prompt)
    record_activity(
        "insight",
        f"Generated {insight_type} for {doc['name']}",
        f"{len(citations)} excerpt(s) analyzed",
    )
    return {
        "type": insight_type,
        "document_id": document_id,
        "document_name": doc["name"],
        "content": content,
        "citations": citations,
        "model": model_name,
        "metadata": {"passages_used": len(citations)},
    }

"""Multi-document comparison service supporting 2 or more indexed PDFs."""

from __future__ import annotations

from typing import Any

from database.document_store import record_activity
from prompts import COMPARISON_SYSTEM_PROMPT
from services.document_service import get_document
from services.gemini_service import generate_json
from services.retrieval_service import build_context_block, retrieve_relevant_chunks

COMPARISON_DIMENSIONS = [
    ("research_objectives", "Research Objectives"),
    ("problem_statements", "Problem Statements"),
    ("methodologies", "Methodologies"),
    ("datasets", "Datasets"),
    ("experimental_approaches", "Experimental Approaches"),
    ("results", "Results"),
    ("limitations", "Limitations"),
    ("similarities", "Similarities"),
    ("differences", "Differences"),
    ("research_gaps", "Research Gaps"),
]


def compare_documents(document_ids: list[str]) -> dict[str, Any]:
    """Compare two or more indexed papers while keeping source references separate."""
    unique_ids = list(dict.fromkeys(doc_id.strip() for doc_id in document_ids if doc_id.strip()))
    if len(unique_ids) < 2:
        raise ValueError("Select at least two distinct documents to compare.")

    docs = [get_document(doc_id) for doc_id in unique_ids]
    for d in docs:
        if d["status"] != "indexed":
            raise ValueError(f"Document '{d['name']}' must be indexed before comparison.")

    query_hint = (
        "research objective problem statement methodology architecture dataset "
        "benchmark experimental approach evaluation results findings limitations future work"
    )

    prompt_sections: list[str] = []
    sources_by_document: dict[str, list[dict[str, Any]]] = {}

    for d in docs:
        chunks = retrieve_relevant_chunks(query_hint, document_id=d["id"], top_k=6)
        sources_by_document[d["id"]] = chunks
        prompt_sections.append(
            f"=== DOCUMENT id={d['id']} filename={d['name']} ===\n{build_context_block(chunks)}"
        )

    parsed, model_name = generate_json(
        COMPARISON_SYSTEM_PROMPT,
        "\n\n".join(prompt_sections),
    )

    raw_dims = parsed.get("dimensions") if isinstance(parsed.get("dimensions"), dict) else {}
    dimensions: list[dict[str, Any]] = []
    for key, title in COMPARISON_DIMENSIONS:
        entry = raw_dims.get(key) if isinstance(raw_dims.get(key), dict) else {}
        per_doc_raw = entry.get("per_document") if isinstance(entry.get("per_document"), dict) else {}
        per_doc = {
            d["id"]: str(per_doc_raw.get(d["id"]) or "Not stated in retrieved excerpts.")
            for d in docs
        } if key not in {"similarities", "differences", "research_gaps"} else {}
        summary = str(entry.get("summary") or "").strip()

        dimensions.append(
            {
                "key": key,
                "title": title,
                "per_document": per_doc,
                "summary": summary,
                # Backward-compatible convenience fields for 2-paper table UI
                "doc_a": per_doc.get(docs[0]["id"], summary),
                "doc_b": per_doc.get(docs[1]["id"], summary) if len(docs) > 1 else summary,
            }
        )

    names = ", ".join(d["name"] for d in docs)
    record_activity("compare", f"Compared {len(docs)} papers", names[:120])

    return {
        "documents": [{"id": d["id"], "name": d["name"]} for d in docs],
        "doc_a_id": docs[0]["id"],
        "doc_a_name": docs[0]["name"],
        "doc_b_id": docs[1]["id"],
        "doc_b_name": docs[1]["name"],
        "explanation": str(parsed.get("explanation") or "").strip(),
        "dimensions": dimensions,
        "sources_by_document": sources_by_document,
        "model": model_name,
    }

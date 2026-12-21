"""Structured 9-section research paper summarization (with map-reduce for long PDFs)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from prompts import SUMMARY_MAP_SYSTEM_PROMPT, SUMMARY_REDUCE_SYSTEM_PROMPT
from services.document_service import get_document
from services.gemini_service import generate_json, generate_text
from services.ingestion_service import extract_pdf_pages
from services.retrieval_service import retrieve_relevant_chunks

SUMMARY_FIELDS = [
    ("title", "Research Title"),
    ("objective", "Research Objective"),
    ("problem_statement", "Problem Statement"),
    ("methodology", "Methodology"),
    ("dataset", "Dataset"),
    ("key_findings", "Key Findings"),
    ("results", "Results"),
    ("limitations", "Limitations"),
    ("future_directions", "Future Research Directions"),
]

# Batches of characters sent to each map call for long documents.
MAP_BATCH_CHARS = 14000
DIRECT_REDUCE_LIMIT = 18000


def _batch_pages_text(pages: list[Any], max_chars: int = MAP_BATCH_CHARS) -> list[str]:
    batches: list[str] = []
    current: list[str] = []
    current_len = 0
    for p in pages:
        block = f"[p. {p.page_number}]\n{p.text}"
        if current and current_len + len(block) > max_chars:
            batches.append("\n\n".join(current))
            current = [block]
            current_len = len(block)
        else:
            current.append(block)
            current_len += len(block)
    if current:
        batches.append("\n\n".join(current))
    return batches


def summarize_document(document_id: str) -> dict[str, Any]:
    """Generate a structured 9-section summary using actual extracted PDF text."""
    doc = get_document(document_id)
    if doc["status"] != "indexed":
        raise ValueError("Document must be successfully indexed before summarization.")

    file_path = doc.get("file_path")
    strategy = "direct"
    if file_path and Path(file_path).exists():
        _total_pages, pages, total_chars = extract_pdf_pages(Path(file_path))
        if total_chars > DIRECT_REDUCE_LIMIT:
            strategy = "map_reduce"
            notes: list[str] = []
            for idx, batch in enumerate(_batch_pages_text(pages), start=1):
                note, _ = generate_text(
                    SUMMARY_MAP_SYSTEM_PROMPT,
                    f"Paper: {doc['name']} — Section batch {idx}\n\n{batch}",
                )
                notes.append(f"--- Batch {idx} ---\n{note}")
            source_material = "\n\n".join(notes)
        else:
            source_material = "\n\n".join(
                f"[p. {p.page_number}]\n{p.text}" for p in pages
            )
    else:
        # Fallback to indexed chunks if the original PDF file was removed externally.
        strategy = "chunk_retrieval"
        chunks = retrieve_relevant_chunks(
            "title objective problem methodology dataset findings results limitations future work",
            document_id=document_id,
            top_k=12,
        )
        source_material = "\n\n".join(
            f"[p. {c.get('page_number', 'N/A')}]\n{c['passage']}" for c in chunks
        )

    parsed, model_name = generate_json(
        SUMMARY_REDUCE_SYSTEM_PROMPT,
        f"Paper filename: {doc['name']}\n\nExtracted content/notes:\n{source_material}",
    )

    sections: dict[str, str] = {}
    for key, _label in SUMMARY_FIELDS:
        val = parsed.get(key)
        sections[key] = str(val).strip() if val else "Not stated in provided excerpts."

    markdown_lines = [f"# {sections['title'] or doc['name']}"]
    for key, label in SUMMARY_FIELDS:
        if key == "title":
            continue
        markdown_lines.append(f"\n### {label}\n{sections[key]}")

    return {
        "document_id": doc["id"],
        "document_name": doc["name"],
        "strategy": strategy,
        "sections": sections,
        "content": "\n".join(markdown_lines),
        "model": model_name,
    }

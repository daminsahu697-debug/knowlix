"""Comprehensive automated tests for KNOWLIX v1 RAG API and safeguards."""

from __future__ import annotations

import hashlib
import math
import sys
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient

KNOWLIX_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = KNOWLIX_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import clear_settings_cache  # noqa: E402
from database.qdrant_client import close_qdrant_client  # noqa: E402
from services.citation_service import validate_citations  # noqa: E402
import services.citation_service as citation_service  # noqa: E402
import services.comparison_service as comparison_service  # noqa: E402
import services.ingestion_service as ingestion_service  # noqa: E402
import services.rag_service as rag_service  # noqa: E402
import services.retrieval_service as retrieval_service  # noqa: E402
import services.summarization_service as summarization_service  # noqa: E402


def _make_pdf_bytes(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        if text:
            page.insert_textbox(pymupdf.Rect(54, 54, 540, 740), text)
    data = doc.tobytes()
    doc.close()
    return data


def _deterministic_vec(text: str, dim: int = 8) -> list[float]:
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    raw = [(digest[i] / 255.0) - 0.5 for i in range(dim)]
    norm = math.sqrt(sum(v * v for v in raw)) or 1.0
    return [v / norm for v in raw]


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("QDRANT_MODE", "local")
    monkeypatch.setenv("QDRANT_LOCAL_PATH", str(tmp_path / "qdrant_storage"))
    monkeypatch.setenv("COLLECTION_NAME", "test_knowlix_docs")
    monkeypatch.setenv("KNOWLIX_DB_PATH", str(tmp_path / "knowlix.db"))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))

    monkeypatch.setattr(
        ingestion_service,
        "embed_documents",
        lambda texts: ([_deterministic_vec(t) for t in texts], "mock-embed"),
    )
    monkeypatch.setattr(
        retrieval_service,
        "embed_query",
        lambda q: (_deterministic_vec(q), "mock-embed"),
    )
    monkeypatch.setattr(
        rag_service,
        "generate_json",
        lambda sys_p, usr_p: (
            {
                "answer": "Paper A studies retrieval-augmented generation [Source 1, p. 1].",
                "cited_source_indices": [1],
                "insufficient_evidence": False,
                "follow_up_questions": ["What dataset was used?", "What were the limitations?"],
            },
            "mock-chat",
        ),
    )
    monkeypatch.setattr(
        rag_service,
        "generate_text",
        lambda sys_p, usr_p: ("Structured insight output (p. 1).", "mock-chat"),
    )
    monkeypatch.setattr(
        citation_service,
        "generate_json",
        lambda sys_p, usr_p: (
            {
                "status": "Grounded",
                "unsupported_claims": [],
                "explanation": "Supported by retrieved source 1.",
            },
            "mock-chat",
        ),
    )
    monkeypatch.setattr(
        summarization_service,
        "generate_json",
        lambda sys_p, usr_p: (
            {
                "title": "Paper A Study",
                "objective": "Evaluate RAG grounding (p. 1)",
                "problem_statement": "Hallucinations in LLM QA (p. 1)",
                "methodology": "Qdrant retrieval (p. 2)",
                "dataset": "SciFact QA (p. 2)",
                "key_findings": "Reduced unsupported claims (p. 2)",
                "results": "38% reduction (p. 2)",
                "limitations": "Higher latency (p. 2)",
                "future_directions": "OCR support (p. 2)",
            },
            "mock-chat",
        ),
    )
    monkeypatch.setattr(
        comparison_service,
        "generate_json",
        lambda sys_p, usr_p: (
            {
                "explanation": "Paper A focuses on RAG; Paper B and C focus on vision and chunking.",
                "dimensions": {
                    "research_objectives": {
                        "per_document": {},
                        "summary": "Distinct research objectives.",
                    }
                },
            },
            "mock-chat",
        ),
    )

    close_qdrant_client()
    clear_settings_cache()
    yield tmp_path
    close_qdrant_client()
    clear_settings_cache()


def test_citation_validator_catches_invalid_refs():
    sources = [
        {
            "source_index": 1,
            "chunk_id": "doc1_chunk_0",
            "document_id": "doc1",
            "document_name": "paper.pdf",
            "page_number": 2,
            "score": 0.8,
            "passage": "Evidence text.",
        }
    ]
    valid = validate_citations("Fact [Source 1, p. 2].", sources, [1])
    assert valid["valid"] is True
    assert len(valid["validated_sources"]) == 1

    bad_source = validate_citations("Fake [Source 9, p. 2].", sources, [9])
    assert bad_source["valid"] is False
    assert "[Source 9, p. 2]" in bad_source["invalid_references"]

    bad_page = validate_citations("Wrong page [Source 1, p. 7].", sources, [1])
    assert bad_page["valid"] is False
    assert "[Source 1, p. 7]" in bad_page["invalid_references"]


def test_full_v1_rag_lifecycle_and_validation(isolated_env: Path):
    import main as backend_main

    pdf_a = _make_pdf_bytes(
        [
            "Paper A studies retrieval-augmented generation for factual QA.",
            "Using Qdrant vector search reduced hallucination on SciFact.",
        ]
    )
    pdf_b = _make_pdf_bytes(
        [
            "Paper B investigates vision transformers trained on ImageNet.",
            "Higher top-1 accuracy came with increased compute cost.",
        ]
    )
    pdf_c = _make_pdf_bytes(
        [
            "Paper C compares recursive chunking sizes of 500, 1000, and 1500 characters.",
        ]
    )
    scanned_empty_pdf = _make_pdf_bytes([""])

    with TestClient(backend_main.app) as client:
        # Health & v1 status (default zero-dependency sqlite vector store!)
        assert client.get("/health").status_code == 200
        status = client.get("/api/v1/status").json()
        assert status["qdrant"]["mode"] == "sqlite_local"

        # Reject non-PDF extension
        bad_ext = client.post(
            "/api/v1/documents/upload",
            files={"file": ("notes.txt", b"hello", "text/plain")},
        )
        assert bad_ext.status_code == 400

        # Reject spoofed PDF without %PDF- magic header
        bad_magic = client.post(
            "/api/v1/documents/upload",
            files={"file": ("fake.pdf", b"not a real pdf binary", "application/pdf")},
        )
        assert bad_magic.status_code == 400

        # Reject scanned / empty-text PDF explicitly with 422 (OCR required)
        empty_resp = client.post(
            "/api/v1/documents/upload",
            files={"file": ("scanned.pdf", scanned_empty_pdf, "application/pdf")},
        )
        assert empty_resp.status_code == 422
        assert "OCR" in empty_resp.json()["detail"]

        # Upload & index valid PDFs
        up_a = client.post(
            "/api/v1/documents/upload",
            files={"file": ("paper_a.pdf", pdf_a, "application/pdf")},
        )
        assert up_a.status_code == 201, up_a.text
        doc_a = up_a.json()
        assert doc_a["status"] == "indexed"
        assert doc_a["page_count"] == 2
        assert doc_a["extracted_chars"] > 20
        assert doc_a["embedded_chunks"] == doc_a["chunk_count"]
        assert doc_a["processing_duration_ms"] is not None
        assert doc_a["vector_size"] == 8

        # Duplicate upload rejected via SHA-256 hash
        dup = client.post(
            "/api/v1/documents/upload",
            files={"file": ("paper_a_copy.pdf", pdf_a, "application/pdf")},
        )
        assert dup.status_code == 409

        doc_b = client.post(
            "/api/v1/documents/upload",
            files={"file": ("paper_b.pdf", pdf_b, "application/pdf")},
        ).json()
        doc_c = client.post(
            "/api/v1/documents/upload",
            files={"file": ("paper_c.pdf", pdf_c, "application/pdf")},
        ).json()

        # Stats match real indexed counts
        stats = client.get("/api/v1/stats").json()
        assert stats["total_documents"] >= 3
        assert stats["indexed_chunks"] == (
            doc_a["chunk_count"] + doc_b["chunk_count"] + doc_c["chunk_count"]
        )

        # Semantic search
        search = client.post(
            "/api/v1/search",
            json={"query": "retrieval augmented generation", "top_k": 3},
        )
        assert search.status_code == 200
        assert len(search.json()["results"]) >= 1

        # RAG Chat with verification & follow-up questions
        chat_resp = client.post(
            "/api/v1/chat",
            json={
                "question": "What does Paper A study?",
                "document_ids": [doc_a["id"]],
            },
        )
        assert chat_resp.status_code == 200
        chat = chat_resp.json()
        assert chat["verification"]["status"] == "Grounded"
        assert chat["verification"]["citation_valid"] is True
        assert len(chat["follow_up_questions"]) == 2

        convos = client.get("/api/v1/conversations").json()
        assert len(convos) == 1
        assert len(convos[0]["messages"]) == 2
        assert client.get(f"/api/v1/conversations/{convos[0]['id']}").status_code == 200

        # 9-section structured summarization
        sum_resp = client.post("/api/v1/summarize", json={"document_id": doc_a["id"]})
        assert sum_resp.status_code == 200
        assert len(sum_resp.json()["sections"]) == 9

        # Multi-document comparison (3 papers!)
        cmp_resp = client.post(
            "/api/v1/compare",
            json={"document_ids": [doc_a["id"], doc_b["id"], doc_c["id"]]},
        )
        assert cmp_resp.status_code == 200
        assert len(cmp_resp.json()["documents"]) == 3
        assert len(cmp_resp.json()["dimensions"]) == 10

        # Delete removes vectors and updates stats
        del_resp = client.delete(f"/api/v1/documents/{doc_a['id']}")
        assert del_resp.status_code == 200
        after = client.get("/api/v1/stats").json()
        assert after["indexed_chunks"] == doc_b["chunk_count"] + doc_c["chunk_count"]

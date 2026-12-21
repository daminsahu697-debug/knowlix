"""KNOWLIX RAG Evaluation Harness (12-question synthetic corpus).

Measures real retrieval and grounding quality:
- Precision@K (fraction of retrieved top-K chunks matching ground-truth pages)
- Recall@K (fraction of ground-truth relevant pages found in top-K)
- Mean Reciprocal Rank (MRR)
- Citation Validity Rate (--live only: backend citation validator passes)
- Grounded Answer Rate (--live only: automated estimate == 'Grounded')
- Unsupported Question Refusal Rate (--live only: declines out-of-scope prompts)

Automated groundedness metrics are estimates, NOT human-reviewed ground truth.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import tempfile
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pymupdf

EVAL_DIR = Path(__file__).resolve().parent
KNOWLIX_ROOT = EVAL_DIR.parent
BACKEND_DIR = KNOWLIX_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


@dataclass
class CaseResult:
    id: str
    type: str
    question: str
    unsupported: bool
    expected_sources: list[str]
    retrieved_top_docs: list[str]
    precision_at_k: float | None
    recall_at_k: float | None
    hit_at_k: bool | None
    reciprocal_rank: float | None
    citation_valid: bool | None = None
    verification_status: str | None = None
    insufficient_evidence: bool | None = None
    answer_excerpt: str | None = None


def compute_mean(values: list[float]) -> float:
    return round(sum(values) / len(values), 4) if values else 0.0


def compute_mrr(reciprocal_ranks: list[float]) -> float:
    return compute_mean(reciprocal_ranks)


def compute_hit_rate(hits: list[bool]) -> float:
    if not hits:
        return 0.0
    return round(sum(1 for h in hits if h) / len(hits), 4)


def has_inline_citation(answer: str) -> bool:
    return bool(re.search(r"\[Source\s+\d+,\s*p\.\s*\d+\]", answer))


def _lexical_hash_vec(text: str, dim: int = 256) -> list[float]:
    vec = [0.0] * dim
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    for tok in tokens:
        h = int(hashlib.md5(tok.encode("utf-8")).hexdigest()[:8], 16)
        vec[h % dim] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _build_pdf(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(54, 54, 540, 740), text)
    data = doc.tobytes()
    doc.close()
    return data


def _load_sample_dataset() -> dict[str, Any]:
    return json.loads((EVAL_DIR / "sample_eval_set.json").read_text(encoding="utf-8"))


def run_evaluation(
    *, top_k: int = 5, live: bool = False, delay_seconds: float = 0.0
) -> dict[str, Any]:
    dataset = _load_sample_dataset()
    corpus = dataset["documents"]
    questions = dataset["questions"]

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        env_keys = (
            "QDRANT_MODE",
            "QDRANT_LOCAL_PATH",
            "COLLECTION_NAME",
            "KNOWLIX_DB_PATH",
            "UPLOAD_DIR",
        )
        saved_env = {k: os.environ.get(k) for k in env_keys}
        os.environ["QDRANT_MODE"] = "local"
        os.environ["QDRANT_LOCAL_PATH"] = str(tmp_path / "qdrant")
        os.environ["COLLECTION_NAME"] = "eval_documents"
        os.environ["KNOWLIX_DB_PATH"] = str(tmp_path / "eval.db")
        os.environ["UPLOAD_DIR"] = str(tmp_path / "uploads")

        from config import clear_settings_cache
        from database.qdrant_client import close_qdrant_client
        import services.embedding_service as embedding_service
        import services.ingestion_service as ingestion_service
        import services.rag_service as rag_service
        import services.retrieval_service as retrieval_service

        clear_settings_cache()
        close_qdrant_client()

        orig_ing_embed = ingestion_service.embed_documents
        orig_ret_embed = retrieval_service.embed_query
        orig_emb_docs = embedding_service.embed_documents
        orig_emb_query = embedding_service.embed_query

        if not live:
            ingestion_service.embed_documents = lambda texts: (
                [_lexical_hash_vec(t) for t in texts],
                "offline-lexical-hash",
            )
            retrieval_service.embed_query = lambda q: (
                _lexical_hash_vec(q),
                "offline-lexical-hash",
            )

        try:
            for doc in corpus:
                ingestion_service.ingest_pdf(doc["filename"], _build_pdf(doc["pages"]))

            cases: list[CaseResult] = []
            for q_idx, item in enumerate(questions):
                if live and delay_seconds > 0 and q_idx > 0:
                    time.sleep(delay_seconds)
                expected_set = {
                    f"{src['doc']}#p{src['page']}" for src in item["expected_sources"]
                }
                is_unsupported = bool(item.get("unsupported", False))

                if live:
                    chat = rag_service.run_rag_chat(question=item["question"], top_k=top_k)
                    hits = chat["citations"]
                    ver = chat["verification"]
                    citation_valid = bool(ver.get("citation_valid"))
                    ver_status = ver.get("status")
                    insuff = bool(chat.get("insufficient_evidence"))
                    answer_excerpt = chat["answer"][:200]
                else:
                    search_out = rag_service.run_semantic_search(
                        item["question"],
                        top_k=top_k,
                    )
                    hits = search_out["results"]
                    citation_valid = None
                    ver_status = None
                    insuff = None
                    answer_excerpt = None

                retrieved_labels = [
                    f"{h['document_name']}#p{h['page_number']}" for h in hits
                ]

                if is_unsupported:
                    p_at_k = None
                    r_at_k = None
                    hit_at_k = None
                    rr = None
                else:
                    matched_unique = {lbl for lbl in retrieved_labels if lbl in expected_set}
                    matched_positions = sum(
                        1 for lbl in retrieved_labels if lbl in expected_set
                    )
                    p_at_k = round(matched_positions / len(retrieved_labels), 4) if retrieved_labels else 0.0
                    r_at_k = round(len(matched_unique) / len(expected_set), 4) if expected_set else 0.0
                    hit_at_k = len(matched_unique) > 0
                    rr = 0.0
                    for rank, lbl in enumerate(retrieved_labels, start=1):
                        if lbl in expected_set:
                            rr = round(1.0 / rank, 4)
                            break

                cases.append(
                    CaseResult(
                        id=item["id"],
                        type=item.get("type", "factual"),
                        question=item["question"],
                        unsupported=is_unsupported,
                        expected_sources=sorted(expected_set),
                        retrieved_top_docs=retrieved_labels,
                        precision_at_k=p_at_k,
                        recall_at_k=r_at_k,
                        hit_at_k=hit_at_k,
                        reciprocal_rank=rr,
                        citation_valid=citation_valid,
                        verification_status=ver_status,
                        insufficient_evidence=insuff,
                        answer_excerpt=answer_excerpt,
                    )
                )

            answerable = [c for c in cases if not c.unsupported]
            unsupported_cases = [c for c in cases if c.unsupported]

            citation_checks = [c.citation_valid for c in cases if c.citation_valid is not None]
            grounded_checks = [
                c.verification_status == "Grounded"
                for c in answerable
                if c.verification_status is not None
            ]
            refusal_checks = [
                bool(c.insufficient_evidence or c.verification_status == "Insufficient evidence")
                for c in unsupported_cases
                if c.verification_status is not None
            ]

            return {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "mode": "live_gemini_rag" if live else "offline_retrieval_demo",
                "dataset_note": dataset["dataset_note"],
                "metrics_disclaimer": (
                    "Automated groundedness and refusal rates are heuristic/LLM estimates "
                    "on a small synthetic corpus, not human-reviewed ground truth."
                ),
                "top_k": top_k,
                "num_documents": len(corpus),
                "num_questions": len(cases),
                "num_answerable": len(answerable),
                "num_unsupported": len(unsupported_cases),
                "metrics": {
                    f"precision_at_{top_k}": compute_mean(
                        [c.precision_at_k for c in answerable if c.precision_at_k is not None]
                    ),
                    f"recall_at_{top_k}": compute_mean(
                        [c.recall_at_k for c in answerable if c.recall_at_k is not None]
                    ),
                    f"hit_rate_at_{top_k}": compute_hit_rate(
                        [bool(c.hit_at_k) for c in answerable]
                    ),
                    "mrr": compute_mrr(
                        [c.reciprocal_rank for c in answerable if c.reciprocal_rank is not None]
                    ),
                    "citation_validity_rate": (
                        compute_hit_rate(citation_checks) if citation_checks else None
                    ),
                    "grounded_answer_rate": (
                        compute_hit_rate(grounded_checks) if grounded_checks else None
                    ),
                    "unsupported_refusal_rate": (
                        compute_hit_rate(refusal_checks) if refusal_checks else None
                    ),
                },
                "cases": [asdict(c) for c in cases],
            }
        finally:
            ingestion_service.embed_documents = orig_ing_embed
            retrieval_service.embed_query = orig_ret_embed
            embedding_service.embed_documents = orig_emb_docs
            embedding_service.embed_query = orig_emb_query
            for k, old_val in saved_env.items():
                if old_val is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = old_val
            close_qdrant_client()
            clear_settings_cache()


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate KNOWLIX RAG quality.")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--live", action="store_true")
    parser.add_argument(
        "--delay",
        type=float,
        default=8.5,
        help="Seconds to pause between live questions to stay within free-tier RPM limits.",
    )
    parser.add_argument("--output", type=Path, default=EVAL_DIR / "latest_results.json")
    args = parser.parse_args()

    report = run_evaluation(
        top_k=args.top_k,
        live=args.live,
        delay_seconds=args.delay if args.live else 0.0,
    )
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Mode: {report['mode']} | Docs: {report['num_documents']} | Questions: {report['num_questions']} | Top-K: {report['top_k']}")
    print(f"Metrics: {json.dumps(report['metrics'], indent=2)}")
    print(f"Saved report: {args.output}")


if __name__ == "__main__":
    main()

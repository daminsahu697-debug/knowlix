"""Automated tests for KNOWLIX 12-question RAG evaluation harness."""

from __future__ import annotations

import sys
from pathlib import Path

KNOWLIX_ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = KNOWLIX_ROOT / "evaluation"
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

from evaluate_rag import (  # noqa: E402
    compute_hit_rate,
    compute_mrr,
    has_inline_citation,
    run_evaluation,
)


def test_metric_helpers():
    assert compute_hit_rate([True, False, True, True]) == 0.75
    assert compute_hit_rate([]) == 0.0
    assert compute_mrr([1.0, 0.5, 0.0]) == 0.5
    assert compute_mrr([]) == 0.0
    assert has_inline_citation("Grounded claim [Source 1, p. 2].") is True
    assert has_inline_citation("Claim without citation.") is False


def test_offline_evaluation_runner_12_questions():
    report = run_evaluation(top_k=5, live=False)
    assert report["mode"] == "offline_retrieval_demo"
    assert report["num_documents"] == 4
    assert report["num_questions"] == 12
    assert report["num_answerable"] == 10
    assert report["num_unsupported"] == 2
    assert 0.0 <= report["metrics"]["precision_at_5"] <= 1.0
    assert 0.0 <= report["metrics"]["recall_at_5"] <= 1.0
    assert 0.0 <= report["metrics"]["mrr"] <= 1.0

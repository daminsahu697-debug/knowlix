"""Service wrapper for running and persisting KNOWLIX RAG evaluation reports."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from config import PROJECT_ROOT

EVAL_DIR = PROJECT_ROOT / "evaluation"
REPORT_PATH = EVAL_DIR / "latest_results.json"


def run_and_save_evaluation(*, top_k: int = 5, live: bool = False) -> dict[str, Any]:
    if str(EVAL_DIR) not in sys.path:
        sys.path.insert(0, str(EVAL_DIR))
    from evaluate_rag import run_evaluation

    report = run_evaluation(top_k=top_k, live=live)
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def load_latest_evaluation() -> dict[str, Any] | None:
    if not REPORT_PATH.exists():
        return None
    return json.loads(REPORT_PATH.read_text(encoding="utf-8"))

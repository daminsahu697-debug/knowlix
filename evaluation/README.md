# RAG Evaluation

KNOWLIX evaluates retrieval quality, citation validity, groundedness, and unsupported-question refusal across **12 questions** and **4 explicitly labeled synthetic PDFs** in [sample_eval_set.json](sample_eval_set.json).

> Automated groundedness metrics are conservative estimates, **not** human-reviewed ground truth or external academic benchmarks.

## Metrics Reported
- **Precision@K** & **Recall@K** against ground-truth `(document, page)` pairs.
- **MRR (Mean Reciprocal Rank)** & **Hit Rate@K**.
- **Citation Validity Rate** *(`--live`)*: backend validator confirms every `[Source N, p. X]` matches a real retrieved chunk & page.
- **Grounded Answer Rate** *(`--live`)*: automated claim-level estimate == `Grounded`.
- **Unsupported Refusal Rate** *(`--live`)*: system safely declines out-of-scope questions.

## Run Commands (from `KNOWLIX/`)
```powershell
# Fast offline retrieval evaluation (no API calls):
.\backend\.venv\Scripts\python.exe evaluation/evaluate_rag.py --top-k 5

# Full live evaluation with Gemini embeddings & generation:
.\backend\.venv\Scripts\python.exe evaluation/evaluate_rag.py --live --top-k 5
```

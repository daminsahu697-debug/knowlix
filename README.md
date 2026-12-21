# KNOWLIX

**Research. Connect. Discover.**

AI-Powered Research Intelligence Platform built with **FastAPI**, the official **Google Gen AI SDK (`google-genai`)**, **LangChain text splitters**, **PyMuPDF**, **Qdrant** (embedded local mode for development + optional remote/Cloud adapter for production), **SQLite**, and **React + Vite + Tailwind CSS**.

---

## Features

- **Minimal Dark-Themed SaaS UI:** Calm, Linear/Notion-inspired React dashboard (`Overview`, `Research Library`, `AI Research Chat`, `Document Comparison`, `Semantic Search`, `AI Insights`, `Settings`) with light-theme toggle.
- **Hardened PDF Ingestion:** Validates extension, `%PDF-` magic header, file size limit, and SHA-256 duplicate detection; extracts text page-by-page via PyMuPDF; explicitly flags scanned/empty PDFs requiring OCR; chunks with LangChain `RecursiveCharacterTextSplitter` preserving exact `page_number`.
- **Real Gemini Embeddings & Generation:** Uses official `google-genai` SDK with `gemini-embedding-001` (`RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY`, dynamic dimension — `3072` verified live) and configurable generation model (`gemini-3.5-flash-lite`).
- **Evidence-Grounded RAG + Citation Validation:** Dedicated system prompts, structured JSON outputs, strict `[Source N, p. X]` validation against real retrieved chunk IDs/pages, automated groundedness status (`Grounded`, `Partially grounded`, `Insufficient evidence`, `Citation validation failed`), and follow-up question suggestions.
- **9-Section Paper Summarization:** Map-reduce strategy for long documents covering title, objective, problem statement, methodology, dataset, key findings, results, limitations, and future directions.
- **Multi-Document Comparison (2–5 Papers):** Side-by-side comparison across 10 dimensions with separated per-paper source attribution.
- **12-Question RAG Evaluation Suite:** Computes `Precision@K`, `Recall@K`, `MRR`, `Hit Rate@K`, `Citation Validity Rate`, `Grounded Answer Rate`, and `Unsupported Refusal Rate`.

---

## System Architecture

```mermaid
flowchart LR
    UI["React + Vite + Tailwind UI"] -->|REST /api/v1| API["FastAPI Backend"]
    API --> ING["Ingestion Service\n(PyMuPDF + LangChain Splitters)"]
    ING --> EMB["Embedding Service\n(gemini-embedding-001)"]
    EMB --> VDB["VectorRepository\n(Qdrant Local / Remote)"]
    API --> META["SQLite Metadata Store\n(Docs, Activity, Chat)"]
    API --> RAG["RAG Service\n(Retrieval + Prompts + Gemini)"]
    VDB --> RAG
    RAG --> CIT["Citation Validator &\nGroundedness Check"]
    CIT --> UI
```

---

## RAG Pipeline Flow

1. **Query Validation & Embedding:** User question is embedded via `gemini-embedding-001` (`task_type="RETRIEVAL_QUERY"`).
2. **Vector Retrieval:** `VectorRepository` queries Qdrant (`cosine` similarity) with optional `document_id` scoping and configurable `RAG_TOP_K` / `RAG_SCORE_THRESHOLD`.
3. **Context Assembly:** Backend attaches strict `[Source N, p. X]` identifiers to each chunk.
4. **Grounded Generation:** Gemini (`google-genai` structured JSON mode) answers strictly from retrieved passages, flagging insufficient evidence and suggesting follow-ups.
5. **Citation Validation & Verification:** Backend verifies every cited source index and page number against the exact retrieved chunks, then estimates groundedness conservatively.

---

## Project Structure

```text
KNOWLIX/
├── backend/
│   ├── main.py                  # FastAPI entrypoint, CORS, lifespan
│   ├── config.py                # Validated env config (local/remote Qdrant)
│   ├── prompts.py               # Centralized system prompts
│   ├── requirements.txt
│   ├── .env.example
│   ├── routes/                  # health, documents, chat, search, summaries, comparison, evaluation, stats
│   ├── services/                # gemini, embedding, chunking, document, ingestion, retrieval, rag, citation, summarization, comparison, evaluation
│   ├── database/                # qdrant_client (dual-mode singleton), repository, document_store (SQLite)
│   ├── schemas/                 # document_schemas, chat_schemas, response_schemas
│   └── utils/                   # file_validation (%PDF-, SHA-256), text_cleaning
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── hooks/
│   │   └── services/api.js
│   ├── vercel.json
│   └── package.json
├── evaluation/
│   ├── evaluate_rag.py          # 12-question evaluation runner
│   ├── sample_eval_set.json     # 4 synthetic PDFs + 12 questions (incl. unsupported)
│   └── README.md
├── tests/                       # test_qdrant_local.py, test_rag_pipeline.py, test_evaluation.py
├── render.yaml
└── README.md
```

---

## Local Setup (No Docker Required)

### 1. Environment Variables
Copy `backend/.env.example` to `backend/.env` and set `GEMINI_API_KEY`. Never commit `backend/.env` or expose keys in `VITE_*` frontend variables.

### 2. Start Backend (`http://localhost:8000`)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --host localhost --port 8000
```
> Keep **one** worker process when `QDRANT_MODE=local` because embedded Qdrant uses a local directory lock.

### 3. Start Frontend (`http://localhost:5173`)
```powershell
cd frontend
npm install
npm run dev
```

---

## API Documentation (`/api/v1`)

Interactive Swagger docs: `http://localhost:8000/docs`

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Readiness probe (Qdrant mode, Gemini config, models) |
| `GET` | `/api/v1/status` | System status, collection stats, RAG parameters |
| `POST` | `/api/v1/documents/upload` | Validate, parse, chunk, embed, and index PDF |
| `GET` | `/api/v1/documents` | List uploaded document metadata |
| `GET` | `/api/v1/documents/{document_id}` | Single document metadata & ingestion metrics |
| `DELETE` | `/api/v1/documents/{document_id}` | Remove Qdrant vectors, PDF file, and metadata |
| `POST` | `/api/v1/chat` | RAG Q&A with citation validation & verification |
| `GET` | `/api/v1/conversations` | List persisted conversations |
| `GET` | `/api/v1/conversations/{conversation_id}` | Fetch conversation history |
| `POST` | `/api/v1/search` | Semantic vector search |
| `POST` | `/api/v1/summarize` | 9-section structured paper summary (map-reduce for long PDFs) |
| `POST` | `/api/v1/compare` | Multi-document comparison (2–5 papers, 10 dimensions) |
| `POST` | `/api/v1/insights` | Findings, gaps, follow-ups, or claim verification |
| `POST` | `/api/v1/evaluate` | Run evaluation suite & persist report |
| `GET` | `/api/v1/evaluation/results` | Fetch latest saved evaluation report |

---

## Evaluation & Tests

```powershell
# Automated pytest suite
.\backend\.venv\Scripts\python.exe -m pytest -v

# Offline retrieval evaluation (no API calls)
.\backend\.venv\Scripts\python.exe evaluation/evaluate_rag.py --top-k 5

# Live Gemini RAG evaluation (12 questions across 4 synthetic PDFs)
.\backend\.venv\Scripts\python.exe evaluation/evaluate_rag.py --live --top-k 5
```

---

## Deployment Notes

- **Frontend (Vercel):** Deploy `frontend/` with `VITE_API_BASE_URL` pointing to your Render backend URL (`frontend/vercel.json` handles SPA routing).
- **Backend (Render):** Use `render.yaml`. For multi-worker production hosting, switch `QDRANT_MODE=remote` and configure `QDRANT_URL` + `QDRANT_API_KEY` (Qdrant Cloud or dedicated server) plus persistent storage for uploaded PDFs rather than relying on an ephemeral filesystem.

---

## Screenshots

*Add screenshots of Overview, Research Library, AI Research Chat (with citations & verification pill), Document Comparison, and AI Insights here.*

---

## Known Limitations & Future Improvements

- Single-user local MVP — authentication and multi-user tenant isolation are not yet implemented.
- Scanned image-only PDFs are explicitly rejected with HTTP 422 rather than indexed; OCR fallback (e.g., Tesseract or Vision OCR) is planned.
- Hybrid retrieval (BM25 + dense vector reranking) and section-aware table parsing are planned enhancements.
- Automated groundedness assessment is an estimate, not formal proof of factual correctness.

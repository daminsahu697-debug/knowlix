# KNOWLIX

**Research. Connect. Discover.**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Vercel-000000?style=flat-square&logo=vercel)](https://knowlix-nu.vercel.app)
[![Backend API](https://img.shields.io/badge/API-Render-46E3B7?style=flat-square&logo=render&logoColor=000)](https://knowlix-api.onrender.com/health)
[![Swagger Docs](https://img.shields.io/badge/Docs-FastAPI-009688?style=flat-square&logo=fastapi)](https://knowlix-api.onrender.com/docs)
[![Database](https://img.shields.io/badge/Vectors-Supabase%20pgvector-3FCF8E?style=flat-square&logo=supabase&logoColor=000)](https://supabase.com)

AI-Powered Research Intelligence Platform that lets you upload academic PDFs, search research knowledge semantically, compare multiple papers side by side, generate structured summaries, and ask citation-verified questions powered by **Google Gemini** and **Retrieval-Augmented Generation (RAG)**.

- **Live App (Vercel):** https://knowlix-nu.vercel.app
- **Backend API (Render):** https://knowlix-api.onrender.com
- **Interactive API Docs:** https://knowlix-api.onrender.com/docs

---

## Features

- **Minimal Dark-Themed SaaS UI:** Clean Linear/Notion-inspired React dashboard (`Overview`, `Research Library`, `AI Research Chat`, `Document Comparison`, `Semantic Search`, `AI Insights`, `Settings`) with light-theme toggle.
- **Hardened PDF Ingestion:** Validates `.pdf` extension, `%PDF-` magic header, size limit, and SHA-256 duplicate detection; extracts text page-by-page with PyMuPDF; explicitly flags scanned/empty PDFs requiring OCR (`HTTP 422`); splits with LangChain `RecursiveCharacterTextSplitter` preserving exact `page_number`.
- **Real Gemini Embeddings & Generation:** Official `google-genai` SDK with `gemini-embedding-001` (`RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY`, dynamic dimension — `3072` verified live) and configurable chat model (`gemini-3.5-flash-lite`).
- **Evidence-Grounded RAG + Citation Validation:** Dedicated system prompts, structured JSON outputs, strict `[Source N, p. X]` validation against real retrieved chunks & page numbers, automated groundedness status (`Grounded`, `Partially grounded`, `Insufficient evidence`, `Citation validation failed`), and follow-up question suggestions.
- **Pluggable Vector & Persistence Backends (`VectorRepository`):**
  - **`supabase`** *(production on Render)*: PostgreSQL + `pgvector` (`vector(3072)`) over HTTPS for permanent cloud persistence of vectors, documents, activity, and chat history.
  - **`sqlite`** *(zero-config local default)*: Embedded SQLite + NumPy exact cosine similarity search — no Docker or external accounts needed.
  - **`qdrant`** *(optional)*: Embedded local or remote Qdrant Cloud.
- **9-Section Paper Summarization:** Map-reduce strategy for long PDFs covering title, objective, problem statement, methodology, dataset, key findings, results, limitations, and future directions.
- **Multi-Document Comparison (2–5 Papers):** Side-by-side comparison across 10 dimensions with separated per-paper source attribution.
- **12-Question RAG Evaluation Harness:** Measures `Precision@K`, `Recall@K`, `MRR`, `Hit Rate@K`, `Citation Validity Rate`, `Grounded Answer Rate`, and `Unsupported Refusal Rate`.

---

## Tech Stack

- **Frontend:** React, Vite, Tailwind CSS v4, Lucide React, React Router
- **Backend:** Python 3.12, FastAPI, Uvicorn, Pydantic v2, PyMuPDF, LangChain text splitters
- **AI / LLM:** Google Gen AI SDK (`google-genai`), `gemini-3.5-flash-lite`, `gemini-embedding-001`
- **Database / Vectors:** Supabase (PostgreSQL + `pgvector`), SQLite + NumPy (local default), Qdrant (optional)
- **Deployment:** Vercel (frontend) & Render (backend)

---

## System Architecture

```mermaid
flowchart LR
    UI["React + Vite + Tailwind\n(Vercel)"] -->|REST /api/v1| API["FastAPI Backend\n(Render)"]
    API --> ING["Ingestion Service\n(PyMuPDF + LangChain)"]
    ING --> EMB["Embedding Service\n(gemini-embedding-001)"]
    EMB --> VDB["VectorRepository\n(Supabase pgvector / SQLite / Qdrant)"]
    API --> META["Metadata & Chat Store\n(Supabase / SQLite)"]
    API --> RAG["RAG Service\n(Retrieval + Prompts + Gemini)"]
    VDB --> RAG
    RAG --> CIT["Citation Validator &\nGroundedness Check"]
    CIT --> UI
```

---

## RAG Pipeline Flow

1. **Query Embedding:** User question is embedded via `gemini-embedding-001` (`task_type="RETRIEVAL_QUERY"`).
2. **Vector Retrieval:** `VectorRepository` performs cosine similarity search with optional `document_id` scoping, `RAG_TOP_K`, and `RAG_SCORE_THRESHOLD`.
3. **Context Assembly:** Backend attaches strict `[Source N, p. X]` identifiers to each chunk.
4. **Grounded Generation:** Gemini answers strictly from retrieved passages, flags insufficient evidence, and suggests follow-ups.
5. **Citation Validation & Verification:** Backend verifies every cited source index and page number against the exact retrieved chunks and estimates groundedness conservatively.

---

## Project Structure

```text
KNOWLIX/
├── backend/
│   ├── main.py                  # FastAPI entrypoint, CORS, lifespan
│   ├── config.py                # Validated env config (supabase / sqlite / qdrant)
│   ├── prompts.py               # Centralized system prompts
│   ├── requirements.txt
│   ├── .env.example
│   ├── routes/                  # health, documents, chat, search, summaries, comparison, evaluation, stats
│   ├── services/                # gemini, embedding, chunking, document, ingestion, retrieval, rag, citation, summarization, comparison, evaluation
│   ├── database/                # supabase_store, supabase_schema.sql, sqlite_vector_store, qdrant_client, repository, document_store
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
├── tests/                       # test_supabase_store, test_sqlite_vector_store, test_qdrant_local, test_rag_pipeline, test_evaluation
├── render.yaml
└── README.md
```

---

## Local Setup (No Docker Required)

### 1. Environment Variables
Copy `backend/.env.example` to `backend/.env` and set `GEMINI_API_KEY`. Defaults to `VECTOR_BACKEND=sqlite` so local development runs with zero external database setup.

### 2. Start Backend (`http://localhost:8000`)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --host localhost --port 8000
```

### 3. Start Frontend (`http://localhost:5173`)
```powershell
cd frontend
npm install
npm run dev
```

---

## API Reference (`/api/v1`)

Interactive Swagger UI: https://knowlix-api.onrender.com/docs

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Readiness probe (vector backend mode, Gemini config, models) |
| `GET` | `/api/v1/status` | System status, collection stats, RAG parameters |
| `POST` | `/api/v1/documents/upload` | Validate, parse, chunk, embed, and index PDF |
| `GET` | `/api/v1/documents` | List uploaded document metadata |
| `GET` | `/api/v1/documents/{document_id}` | Single document metadata & ingestion metrics |
| `DELETE` | `/api/v1/documents/{document_id}` | Remove vectors, PDF file, and metadata |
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

## Tests & Evaluation

```powershell
# Automated pytest suite (14 tests)
.\backend\.venv\Scripts\python.exe -m pytest -v

# Offline 12-question retrieval evaluation
.\backend\.venv\Scripts\python.exe evaluation/evaluate_rag.py --top-k 5

# Live Gemini RAG evaluation (paced for free-tier RPM limits)
.\backend\.venv\Scripts\python.exe evaluation/evaluate_rag.py --live --top-k 5 --delay 8.5
```

---

## Deployment

- **Frontend (Vercel):** Deployed at https://knowlix-nu.vercel.app with `VITE_API_BASE_URL=https://knowlix-api.onrender.com`. SPA routing handled by `frontend/vercel.json`.
- **Backend (Render):** Deployed at https://knowlix-api.onrender.com via `render.yaml` (`VECTOR_BACKEND=supabase`, `SUPABASE_URL`, `SUPABASE_KEY`, `GEMINI_API_KEY`, `FRONTEND_ORIGIN=https://knowlix-nu.vercel.app`).
- **Database (Supabase):** Run `backend/database/supabase_schema.sql` once in the SQL Editor to create all tables and the `match_knowlix_chunks` pgvector RPC.

---

## Known Limitations & Future Improvements

- Single-user MVP — authentication and multi-user tenant isolation are not yet implemented.
- Scanned image-only PDFs are explicitly rejected (`HTTP 422`); OCR fallback is planned.
- Hybrid retrieval (BM25 + dense vector reranking) and table-aware chunking are planned enhancements.
- Automated groundedness assessment is an estimate, not formal proof of factual correctness.

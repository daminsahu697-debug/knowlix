"""KNOWLIX FastAPI application entrypoint.

Research. Connect. Discover.
Wires PyMuPDF ingestion, LangChain chunking, official Google Gen AI SDK
(gemini-embedding-001 + configurable generation model), dual-mode Qdrant
vector storage (embedded local default / optional remote), SQLite metadata
persistence, citation validation, answer groundedness checks, and RAG eval.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import get_settings
from database.document_store import init_document_store
from database.qdrant_client import QdrantServiceError, close_qdrant_client
from database.repository import get_vector_repository
from routes.chat import router as chat_router
from routes.comparison import router as comparison_router
from routes.documents import router as documents_router
from routes.evaluation import router as evaluation_router
from routes.health import router as health_router
from routes.search import router as search_router
from routes.stats import router as stats_router
from routes.summaries import router as summaries_router

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level, logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize metadata DB & singleton Qdrant client; release cleanly on exit."""
    current = get_settings()
    for warning in current.validate():
        logger.warning(warning)

    init_document_store()
    current.upload_path.mkdir(parents=True, exist_ok=True)

    try:
        repo = get_vector_repository()
        db_status = repo.init()
        logger.info(
            "KNOWLIX API started (vector_backend=%s, mode=%s, collection=%s, chat=%s, embed=%s, gemini_configured=%s)",
            current.vector_backend,
            db_status["mode"],
            current.collection_name,
            current.gemini_model,
            current.gemini_embedding_model,
            current.gemini_configured,
        )
    except QdrantServiceError as exc:
        logger.error("Vector store startup initialization failed: %s", exc)
        raise

    try:
        yield
    finally:
        if current.vector_backend == "qdrant":
            close_qdrant_client()


app = FastAPI(
    title="KNOWLIX API",
    description="AI-Powered Research Intelligence Platform — Research. Connect. Discover.",
    version="1.0.0",
    lifespan=lifespan,
)

configured_origins = [
    origin.strip()
    for origin in settings.frontend_origin.split(",")
    if origin.strip()
]
for dev_origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
    if dev_origin not in configured_origins:
        configured_origins.append(dev_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=configured_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(documents_router)
app.include_router(chat_router)
app.include_router(search_router)
app.include_router(summaries_router)
app.include_router(comparison_router)
app.include_router(evaluation_router)
app.include_router(stats_router)

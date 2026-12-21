"""Centralized, validated configuration for KNOWLIX backend.

Supports both embedded local Qdrant (``QDRANT_MODE=local`` — zero Docker setup)
and remote Qdrant Cloud / server (``QDRANT_MODE=remote``) behind one typed
settings object. Never prints or exposes secret API keys.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent

load_dotenv(BACKEND_DIR / ".env", override=False)
load_dotenv(PROJECT_ROOT / ".env", override=False)


class ConfigurationError(ValueError):
    """Raised when required backend configuration values are invalid."""


def _resolve_backend_path(raw_path: str) -> Path:
    path = Path(raw_path).expanduser()
    if path.is_absolute():
        return path.resolve()
    return (BACKEND_DIR / path).resolve()


def _parse_int(name: str, default: int, *, minimum: int = 1) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be an integer (got {raw!r}).") from exc
    if value < minimum:
        raise ConfigurationError(f"{name} must be >= {minimum} (got {value}).")
    return value


def _parse_optional_float(name: str) -> float | None:
    raw = os.getenv(name, "").strip()
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be a float (got {raw!r}).") from exc
    if not (-1.0 <= value <= 1.0):
        raise ConfigurationError(
            f"{name} must be between -1.0 and 1.0 for cosine similarity (got {value})."
        )
    return value


@dataclass(frozen=True)
class Settings:
    """Validated runtime settings for KNOWLIX FastAPI services."""

    # Gemini API
    gemini_api_key: str
    gemini_model: str
    gemini_embedding_model: str
    gemini_timeout_seconds: int

    # Vector DB backend: 'sqlite' (zero-dependency local default), 'supabase', or 'qdrant'
    vector_backend: str
    # Supabase (PostgreSQL + pgvector over HTTPS)
    supabase_url: str
    supabase_key: str
    # Qdrant (optional, used when VECTOR_BACKEND=qdrant)
    qdrant_mode: str
    qdrant_local_path: str
    qdrant_url: str
    qdrant_api_key: str
    collection_name: str

    # Storage & upload limits
    upload_dir: str
    max_upload_size_mb: int
    db_path: str

    # RAG & chunking
    rag_top_k: int
    rag_score_threshold: float | None
    chunk_size: int
    chunk_overlap: int

    # Server
    frontend_origin: str
    log_level: str

    # Compatibility alias for earlier modules
    @property
    def qdrant_collection(self) -> str:
        return self.collection_name

    @property
    def qdrant_storage_dir(self) -> Path:
        return _resolve_backend_path(self.qdrant_local_path)

    @property
    def upload_path(self) -> Path:
        return _resolve_backend_path(self.upload_dir)

    @property
    def metadata_db_path(self) -> Path:
        return _resolve_backend_path(self.db_path)

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key and not self.gemini_api_key.startswith("your_"))

    def validate(self) -> list[str]:
        """Validate configuration invariants and return non-fatal warnings."""
        warnings: list[str] = []
        if self.vector_backend not in {"sqlite", "supabase", "qdrant"}:
            raise ConfigurationError(
                f"VECTOR_BACKEND must be 'sqlite', 'supabase', or 'qdrant' (got {self.vector_backend!r})."
            )
        if self.vector_backend == "supabase" and (not self.supabase_url or not self.supabase_key):
            raise ConfigurationError(
                "SUPABASE_URL and SUPABASE_KEY must be set when VECTOR_BACKEND='supabase'."
            )
        if self.vector_backend == "qdrant" and self.qdrant_mode not in {"local", "remote"}:
            raise ConfigurationError(
                f"QDRANT_MODE must be 'local' or 'remote' (got {self.qdrant_mode!r})."
            )
        if self.vector_backend == "qdrant" and self.qdrant_mode == "remote" and not self.qdrant_url:
            raise ConfigurationError(
                "QDRANT_URL must be set when VECTOR_BACKEND='qdrant' and QDRANT_MODE='remote'."
            )
        if self.chunk_overlap >= self.chunk_size:
            raise ConfigurationError(
                f"CHUNK_OVERLAP ({self.chunk_overlap}) must be smaller than "
                f"CHUNK_SIZE ({self.chunk_size})."
            )
        if not self.gemini_configured:
            warnings.append(
                "GEMINI_API_KEY is not configured. AI generation and embeddings will return HTTP 502 until set in backend/.env."
            )
        return warnings


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached validated Settings loaded from environment variables."""
    vector_backend = (os.getenv("VECTOR_BACKEND", "sqlite").strip() or "sqlite").lower()
    qdrant_mode = (os.getenv("QDRANT_MODE", "local").strip() or "local").lower()
    # Accept COLLECTION_NAME (master spec) or legacy QDRANT_COLLECTION seamlessly.
    collection_name = (
        os.getenv("COLLECTION_NAME", "").strip()
        or os.getenv("QDRANT_COLLECTION", "").strip()
        or "knowlix_documents"
    )
    settings = Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=(
            os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
            or "gemini-3.5-flash-lite"
        ),
        gemini_embedding_model=(
            os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001").strip()
            or "gemini-embedding-001"
        ),
        gemini_timeout_seconds=_parse_int("GEMINI_TIMEOUT_SECONDS", 45, minimum=5),
        vector_backend=vector_backend,
        supabase_url=os.getenv("SUPABASE_URL", "").strip(),
        supabase_key=os.getenv("SUPABASE_KEY", "").strip(),
        qdrant_mode=qdrant_mode,
        qdrant_local_path=(
            os.getenv("QDRANT_LOCAL_PATH", "./qdrant_storage").strip()
            or "./qdrant_storage"
        ),
        qdrant_url=os.getenv("QDRANT_URL", "").strip(),
        qdrant_api_key=os.getenv("QDRANT_API_KEY", "").strip(),
        collection_name=collection_name,
        upload_dir=os.getenv("UPLOAD_DIR", "./data/uploads").strip() or "./data/uploads",
        max_upload_size_mb=_parse_int("MAX_UPLOAD_SIZE_MB", 20, minimum=1),
        db_path=os.getenv("KNOWLIX_DB_PATH", "./data/knowlix.db").strip()
        or "./data/knowlix.db",
        rag_top_k=_parse_int("RAG_TOP_K", 5, minimum=1),
        rag_score_threshold=_parse_optional_float("RAG_SCORE_THRESHOLD"),
        chunk_size=_parse_int("CHUNK_SIZE", 1000, minimum=100),
        chunk_overlap=_parse_int("CHUNK_OVERLAP", 150, minimum=0),
        frontend_origin=os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").strip(),
        log_level=(os.getenv("LOG_LEVEL", "INFO").strip() or "INFO").upper(),
    )
    settings.validate()
    return settings


def clear_settings_cache() -> None:
    """Clear cached settings (used in tests)."""
    get_settings.cache_clear()

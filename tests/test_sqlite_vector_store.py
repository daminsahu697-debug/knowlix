"""Tests for the zero-dependency SQLite + NumPy persistent vector store."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

KNOWLIX_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = KNOWLIX_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import clear_settings_cache  # noqa: E402
from database.qdrant_client import InvalidVectorDimensionError  # noqa: E402
from database.sqlite_vector_store import (  # noqa: E402
    init_sqlite_vector_store,
    sqlite_collection_exists,
    sqlite_create_collection,
    sqlite_delete_document_vectors,
    sqlite_get_collection_info,
    sqlite_search_similar,
    sqlite_upsert_vectors,
)


@pytest.fixture()
def isolated_sqlite_vec(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("VECTOR_BACKEND", "sqlite")
    monkeypatch.setenv("KNOWLIX_DB_PATH", str(tmp_path / "vec.db"))
    monkeypatch.setenv("COLLECTION_NAME", "sqlite_test_col")
    clear_settings_cache()
    yield tmp_path / "vec.db"
    clear_settings_cache()


def test_sqlite_vector_crud_and_filtering(isolated_sqlite_vec: Path):
    status = init_sqlite_vector_store()
    assert status["mode"] == "sqlite_local"
    assert sqlite_collection_exists() is False

    records = [
        {
            "id": "c1",
            "vector": [0.95, 0.05, 0.0, 0.0],
            "payload": {"document_id": "doc_a", "page_number": 1, "chunk_text": "RAG grounding"},
        },
        {
            "id": "c2",
            "vector": [0.0, 0.05, 0.95, 0.0],
            "payload": {"document_id": "doc_b", "page_number": 2, "chunk_text": "Vision models"},
        },
    ]
    assert sqlite_upsert_vectors(records) == 2
    assert sqlite_collection_exists() is True
    assert sqlite_get_collection_info()["points_count"] == 2
    assert sqlite_get_collection_info()["vector_size"] == 4

    # Idempotent upsert
    assert sqlite_upsert_vectors([records[0]]) == 1
    assert sqlite_get_collection_info()["points_count"] == 2

    # Dimension validation
    with pytest.raises(InvalidVectorDimensionError):
        sqlite_create_collection(vector_size=8)

    hits = sqlite_search_similar([0.99, 0.01, 0.0, 0.0], limit=2)
    assert hits[0]["payload"]["document_id"] == "doc_a"
    assert hits[0]["score"] > hits[1]["score"]

    scoped = sqlite_search_similar([0.99, 0.01, 0.0, 0.0], limit=5, document_id="doc_b")
    assert len(scoped) == 1
    assert scoped[0]["payload"]["document_id"] == "doc_b"

    assert sqlite_delete_document_vectors("doc_a") is True
    assert sqlite_get_collection_info()["points_count"] == 1


def test_sqlite_vector_persistence_across_processes(tmp_path: Path):
    db_file = tmp_path / "persist_vec.db"
    env = os.environ.copy()
    env["VECTOR_BACKEND"] = "sqlite"
    env["KNOWLIX_DB_PATH"] = str(db_file)
    env["COLLECTION_NAME"] = "persist_sqlite"

    writer = subprocess.run(
        [
            sys.executable,
            "-c",
            f"""
import sys
sys.path.insert(0, r"{BACKEND_DIR}")
from database.sqlite_vector_store import sqlite_upsert_vectors
sqlite_upsert_vectors([{{"id": "p1", "vector": [1.0, 0.0, 0.0], "payload": {{"document_id": "d1"}}}}])
""",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert writer.returncode == 0, writer.stderr

    reader = subprocess.run(
        [
            sys.executable,
            "-c",
            f"""
import json, sys
sys.path.insert(0, r"{BACKEND_DIR}")
from database.sqlite_vector_store import sqlite_search_similar
hits = sqlite_search_similar([1.0, 0.0, 0.0], limit=1)
print(json.dumps({{"count": len(hits), "doc": hits[0]["payload"]["document_id"]}}))
""",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert reader.returncode == 0, reader.stderr
    assert json.loads(reader.stdout.strip().splitlines()[-1]) == {"count": 1, "doc": "d1"}

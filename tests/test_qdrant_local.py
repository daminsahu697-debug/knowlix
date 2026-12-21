"""Automated tests for KNOWLIX embedded local Qdrant service and FastAPI lifecycle.

Run from KNOWLIX/:
    backend\\.venv\\Scripts\\python.exe -m pytest -v
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

KNOWLIX_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = KNOWLIX_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import clear_settings_cache, get_settings  # noqa: E402
from database.qdrant_client import (  # noqa: E402
    CollectionNotFoundError,
    InvalidVectorDimensionError,
    QdrantServiceError,
    close_qdrant_client,
    collection_exists,
    create_collection,
    delete_document_vectors,
    get_collection_info,
    get_qdrant_client,
    infer_embedding_dimension,
    init_qdrant,
    search_similar,
    upsert_vectors,
)


@pytest.fixture()
def isolated_qdrant(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Point QDRANT_LOCAL_PATH to a clean temporary directory per test."""
    storage_dir = tmp_path / "qdrant_storage"
    monkeypatch.setenv("VECTOR_BACKEND", "qdrant")
    monkeypatch.setenv("QDRANT_MODE", "local")
    monkeypatch.setenv("QDRANT_LOCAL_PATH", str(storage_dir))
    monkeypatch.setenv("QDRANT_COLLECTION", "test_research_chunks")
    close_qdrant_client()
    clear_settings_cache()
    yield storage_dir
    close_qdrant_client()
    clear_settings_cache()


def test_config_uses_local_path_without_cloud_credentials(isolated_qdrant: Path):
    settings = get_settings()
    assert settings.qdrant_mode == "local"
    assert settings.qdrant_storage_dir == isolated_qdrant.resolve()
    assert settings.qdrant_collection == "test_research_chunks"
    assert settings.qdrant_url == ""
    assert settings.qdrant_api_key == ""


def test_singleton_client_and_conflicting_path_guard(
    isolated_qdrant: Path, tmp_path: Path
):
    status = init_qdrant()
    assert status["mode"] == "embedded_local"
    assert Path(status["storage_path"]) == isolated_qdrant.resolve()
    assert isolated_qdrant.exists()

    first = get_qdrant_client()
    second = get_qdrant_client()
    assert first is second

    other_dir = tmp_path / "other_storage"
    with pytest.raises(QdrantServiceError):
        get_qdrant_client(storage_path=other_dir)


def test_collection_creation_uses_dynamic_embedding_dimension(isolated_qdrant: Path):
    sample_embeddings = [
        [0.12, 0.85, 0.33, 0.44, 0.19],
        [0.10, 0.80, 0.30, 0.40, 0.21],
    ]
    dim = infer_embedding_dimension(sample_embeddings)
    assert dim == 5

    assert collection_exists("dynamic_dim_col") is False
    assert create_collection(vector_size=dim, collection_name="dynamic_dim_col") is True
    assert collection_exists("dynamic_dim_col") is True
    # Re-creating with matching dimension is idempotent.
    assert create_collection(vector_size=dim, collection_name="dynamic_dim_col") is False

    # Reject invalid and mismatched dimensions.
    with pytest.raises(InvalidVectorDimensionError):
        create_collection(vector_size=0, collection_name="bad_col")
    with pytest.raises(InvalidVectorDimensionError):
        create_collection(vector_size=dim + 2, collection_name="dynamic_dim_col")


def test_upsert_search_info_and_delete(isolated_qdrant: Path):
    records = [
        {
            "id": "doc_rag_chunk_0",
            "vector": [0.95, 0.05, 0.02, 0.01],
            "payload": {
                "document_id": "doc_rag",
                "page": 2,
                "text": "Retrieval-augmented generation grounds LLM outputs.",
            },
        },
        {
            "id": "doc_rag_chunk_1",
            "vector": [0.88, 0.12, 0.04, 0.03],
            "payload": {
                "document_id": "doc_rag",
                "page": 5,
                "text": "Vector databases accelerate semantic nearest-neighbor lookup.",
            },
        },
        {
            "id": "doc_cv_chunk_0",
            "vector": [0.02, 0.04, 0.96, 0.08],
            "payload": {
                "document_id": "doc_cv",
                "page": 1,
                "text": "Convolutional neural networks extract spatial image features.",
            },
        },
    ]

    inserted = upsert_vectors(records)
    assert inserted == 3

    info = get_collection_info()
    assert info["exists"] is True
    assert info["points_count"] == 3
    assert info["vector_size"] == 4
    assert info["distance"].lower() == "cosine"

    # Re-upsert same IDs stays idempotent (count stays 3).
    assert upsert_vectors([records[0]]) == 1
    assert get_collection_info()["points_count"] == 3

    # Dimension mismatch rejected cleanly.
    with pytest.raises(InvalidVectorDimensionError):
        upsert_vectors([{"vector": [0.1, 0.2], "payload": {"document_id": "bad"}}])

    # Unfiltered similarity search ranks RAG chunk first.
    rag_results = search_similar(query_vector=[0.96, 0.04, 0.01, 0.01], limit=2)
    assert len(rag_results) == 2
    assert rag_results[0]["payload"]["document_id"] == "doc_rag"
    assert rag_results[0]["payload"]["record_id"] == "doc_rag_chunk_0"
    assert rag_results[0]["score"] > rag_results[1]["score"]

    # Filtered search restricts to target document_id.
    cv_only = search_similar(
        query_vector=[0.96, 0.04, 0.01, 0.01],
        limit=5,
        document_id="doc_cv",
    )
    assert len(cv_only) == 1
    assert cv_only[0]["payload"]["document_id"] == "doc_cv"

    # Deleting doc_rag removes only doc_rag vectors.
    assert delete_document_vectors("doc_rag") is True
    assert get_collection_info()["points_count"] == 1
    remaining = search_similar(query_vector=[0.02, 0.04, 0.96, 0.08], limit=5)
    assert len(remaining) == 1
    assert remaining[0]["payload"]["document_id"] == "doc_cv"

    with pytest.raises(CollectionNotFoundError):
        get_collection_info("missing_collection")


def test_persistence_across_separate_backend_processes(tmp_path: Path):
    """Simulate a real FastAPI restart by writing in one process and reading in another."""
    storage_dir = tmp_path / "persistent_qdrant"
    env = os.environ.copy()
    env["QDRANT_LOCAL_PATH"] = str(storage_dir)
    env["QDRANT_COLLECTION"] = "persist_check"

    writer_code = f"""
import sys
sys.path.insert(0, r"{BACKEND_DIR}")
from database.qdrant_client import close_qdrant_client, upsert_vectors, get_collection_info
upsert_vectors([
    {{"id": "p1", "vector": [0.9, 0.1, 0.0], "payload": {{"document_id": "paper_1", "page": 1}}}},
    {{"id": "p2", "vector": [0.0, 0.1, 0.9], "payload": {{"document_id": "paper_2", "page": 3}}}},
])
info = get_collection_info()
close_qdrant_client()
assert info["points_count"] == 2
"""
    writer = subprocess.run(
        [sys.executable, "-c", writer_code],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert writer.returncode == 0, f"Writer failed: {writer.stderr}\n{writer.stdout}"

    reader_code = f"""
import json, sys
sys.path.insert(0, r"{BACKEND_DIR}")
from database.qdrant_client import (
    close_qdrant_client,
    collection_exists,
    get_collection_info,
    search_similar,
)
assert collection_exists() is True
info = get_collection_info()
hits = search_similar([0.92, 0.08, 0.0], limit=1)
close_qdrant_client()
print(json.dumps({{"points_count": info["points_count"], "vector_size": info["vector_size"], "top_doc": hits[0]["payload"]["document_id"]}}))
"""
    reader = subprocess.run(
        [sys.executable, "-c", reader_code],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert reader.returncode == 0, f"Reader failed: {reader.stderr}\n{reader.stdout}"

    payload = json.loads(reader.stdout.strip().splitlines()[-1])
    assert payload == {"points_count": 2, "vector_size": 3, "top_doc": "paper_1"}


def test_fastapi_endpoints_and_restart_persistence(isolated_qdrant: Path):
    import main as backend_main

    # First FastAPI startup/shutdown cycle writes data.
    with TestClient(backend_main.app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        body = health.json()
        assert body["status"] == "ok"
        assert body["vector_db"]["mode"] == "embedded_local"

        upsert_vectors(
            [
                {
                    "id": "api_chunk_1",
                    "vector": [0.3, 0.7, 0.1, 0.2, 0.5, 0.9],
                    "payload": {"document_id": "doc_api", "page": 4},
                }
            ]
        )

    # Second FastAPI startup/shutdown cycle verifies lock release and persistence.
    with TestClient(backend_main.app) as client:
        status_resp = client.get("/api/v1/status")
        assert status_resp.status_code == 200
        data = status_resp.json()
        assert data["qdrant"]["mode"] == "embedded_local"
        assert data["qdrant"]["collection_exists"] is True
        assert data["qdrant"]["points_count"] == 1
        assert data["qdrant"]["vector_size"] == 6

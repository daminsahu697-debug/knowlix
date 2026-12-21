"""Unit tests for Supabase (PostgreSQL + pgvector) adapter and config guards."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

KNOWLIX_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = KNOWLIX_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import ConfigurationError, clear_settings_cache, get_settings  # noqa: E402
from database import supabase_store  # noqa: E402


class _FakeQuery:
    def __init__(self, store: dict, table: str):
        self.store = store
        self.table = table
        self._op = "select"
        self._payload = None
        self._filters: dict[str, object] = {}

    def select(self, *_args, **_kwargs):
        self._op = "select"
        return self

    def upsert(self, rows, **_kwargs):
        self._op = "upsert"
        self._payload = rows
        return self

    def insert(self, row):
        self._op = "insert"
        self._payload = row
        return self

    def update(self, row):
        self._op = "update"
        self._payload = row
        return self

    def delete(self):
        self._op = "delete"
        return self

    def eq(self, key: str, value: object):
        self._filters[key] = value
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def execute(self):
        rows = self.store.setdefault(self.table, [])
        if self._op == "upsert":
            for item in self._payload:
                rows[:] = [r for r in rows if r.get("point_id") != item.get("point_id")]
                rows.append(item)
            return SimpleNamespace(data=self._payload, count=len(self._payload))
        if self._op == "insert":
            rows.append(self._payload)
            return SimpleNamespace(data=[self._payload], count=1)
        if self._op == "delete":
            kept = [
                r for r in rows if not all(r.get(k) == v for k, v in self._filters.items())
            ]
            rows[:] = kept
            return SimpleNamespace(data=[], count=0)
        matched = [
            r for r in rows if all(r.get(k) == v for k, v in self._filters.items())
        ]
        return SimpleNamespace(data=matched, count=len(matched))


class _FakeSupabaseClient:
    def __init__(self):
        self.store: dict[str, list[dict]] = {}
        self.last_rpc = None

    def table(self, name: str):
        return _FakeQuery(self.store, name)

    def rpc(self, fn_name: str, params: dict):
        self.last_rpc = (fn_name, params)
        rows = [
            {
                "point_id": r["point_id"],
                "score": 0.91,
                "payload": r["payload"],
            }
            for r in self.store.get("knowlix_chunks", [])
            if r["collection_name"] == params["target_collection"]
            and (
                not params.get("filter_document_ids")
                or r["document_id"] in params["filter_document_ids"]
            )
        ]
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=rows[: params["match_count"]]))


def test_supabase_config_requires_url_and_key(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("VECTOR_BACKEND", "supabase")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    clear_settings_cache()
    with pytest.raises(ConfigurationError):
        get_settings()
    clear_settings_cache()


def test_supabase_vector_and_metadata_adapter(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("VECTOR_BACKEND", "supabase")
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "fake-service-role-key")
    monkeypatch.setenv("COLLECTION_NAME", "knowlix_documents")
    clear_settings_cache()

    fake = _FakeSupabaseClient()
    monkeypatch.setattr(supabase_store, "get_supabase_client", lambda: fake)

    try:
        assert supabase_store.supabase_upsert_vectors(
            [
                {
                    "id": "doc1_chunk_0",
                    "vector": [0.9, 0.1, 0.0],
                    "payload": {"document_id": "doc1", "page_number": 1, "chunk_text": "hello"},
                },
                {
                    "id": "doc2_chunk_0",
                    "vector": [0.1, 0.9, 0.0],
                    "payload": {"document_id": "doc2", "page_number": 2, "chunk_text": "world"},
                },
            ]
        ) == 2

        assert supabase_store.supabase_collection_exists() is True
        info = supabase_store.supabase_get_collection_info()
        assert info["mode"] == "supabase_pgvector"
        assert info["points_count"] == 2
        assert info["vector_size"] == 3

        hits = supabase_store.supabase_search_similar(
            [0.9, 0.1, 0.0],
            limit=3,
            document_id="doc1",
        )
        assert len(hits) == 1
        assert hits[0]["payload"]["document_id"] == "doc1"
        assert fake.last_rpc[0] == "match_knowlix_chunks"

        assert supabase_store.supabase_delete_document_vectors("doc1") is True
        assert supabase_store.supabase_get_collection_info()["points_count"] == 1
    finally:
        supabase_store.reset_supabase_client()
        clear_settings_cache()

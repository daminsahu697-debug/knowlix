-- KNOWLIX Supabase Schema (PostgreSQL + pgvector)
-- Paste and run this once in your Supabase Project → SQL Editor.

CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Research documents metadata
CREATE TABLE IF NOT EXISTS knowlix_documents (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    file_path TEXT,
    file_hash TEXT,
    size_bytes BIGINT NOT NULL,
    page_count INT,
    extracted_chars INT NOT NULL DEFAULT 0,
    chunk_count INT NOT NULL DEFAULT 0,
    embedded_chunks INT NOT NULL DEFAULT 0,
    processing_duration_ms INT,
    embedding_model TEXT,
    vector_size INT,
    status TEXT NOT NULL,
    error_message TEXT,
    uploaded_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_knowlix_docs_hash
    ON knowlix_documents (file_hash);

-- 2. Chunk embeddings (exact cosine similarity via pgvector; supports 3072-dim gemini-embedding-001)
CREATE TABLE IF NOT EXISTS knowlix_chunks (
    point_id TEXT PRIMARY KEY,
    collection_name TEXT NOT NULL DEFAULT 'knowlix_documents',
    document_id TEXT NOT NULL,
    embedding vector(3072) NOT NULL,
    vector_size INT NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_knowlix_chunks_collection_doc
    ON knowlix_chunks (collection_name, document_id);

-- 3. Activity log
CREATE TABLE IF NOT EXISTS knowlix_activities (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL,
    title TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    timestamp TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

-- 4. Chat sessions & messages
CREATE TABLE IF NOT EXISTS knowlix_chat_sessions (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    selected_doc_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE TABLE IF NOT EXISTS knowlix_chat_messages (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES knowlix_chat_sessions(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    citations JSONB NOT NULL DEFAULT '[]'::jsonb,
    verification JSONB,
    follow_up_questions JSONB NOT NULL DEFAULT '[]'::jsonb,
    timestamp TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_knowlix_messages_session
    ON knowlix_chat_messages (session_id, timestamp);

-- 5. Exact cosine similarity search RPC (supports optional document scoping & threshold)
CREATE OR REPLACE FUNCTION match_knowlix_chunks(
    query_embedding vector(3072),
    target_collection TEXT DEFAULT 'knowlix_documents',
    match_count INT DEFAULT 5,
    filter_document_ids TEXT[] DEFAULT NULL,
    min_score FLOAT DEFAULT NULL
)
RETURNS TABLE (
    point_id TEXT,
    score FLOAT,
    payload JSONB
)
LANGUAGE sql STABLE
AS $$
    SELECT
        kc.point_id,
        1 - (kc.embedding <=> query_embedding) AS score,
        kc.payload
    FROM knowlix_chunks kc
    WHERE kc.collection_name = target_collection
      AND (
          filter_document_ids IS NULL
          OR array_length(filter_document_ids, 1) IS NULL
          OR kc.document_id = ANY(filter_document_ids)
      )
      AND (
          min_score IS NULL
          OR (1 - (kc.embedding <=> query_embedding)) >= min_score
      )
    ORDER BY kc.embedding <=> query_embedding ASC
    LIMIT GREATEST(match_count, 1);
$$;

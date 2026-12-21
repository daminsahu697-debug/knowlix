"""Pydantic v2 request and response schemas for the KNOWLIX API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class DocumentOut(BaseModel):
    id: str
    name: str
    size_bytes: int
    page_count: int | None = None
    chunk_count: int = 0
    embedding_model: str | None = None
    vector_size: int | None = None
    status: str
    error_message: str | None = None
    uploaded_at: str


class ActivityOut(BaseModel):
    id: str
    type: str
    title: str
    detail: str = ""
    timestamp: str


class StatsOut(BaseModel):
    total_documents: int
    indexed_chunks: int
    research_sessions: int
    research_questions: int
    questions_answered: int


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    document_ids: list[str] | None = None
    top_k: int = Field(default=6, ge=1, le=25)


class CitationOut(BaseModel):
    chunk_id: str
    document_id: str
    document_name: str
    page_number: int | None = None
    score: float
    passage: str


class SearchResponse(BaseModel):
    query: str
    results: list[CitationOut]


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    document_ids: list[str] = Field(default_factory=list)
    session_id: str | None = None
    top_k: int = Field(default=6, ge=1, le=20)


class ChatResponse(BaseModel):
    session_id: str
    session_title: str
    answer: str
    citations: list[CitationOut]
    model: str


class CompareRequest(BaseModel):
    document_ids: list[str] = Field(..., min_length=2, max_length=2)


class ComparisonDimension(BaseModel):
    key: str
    title: str
    doc_a: str
    doc_b: str


class CompareResponse(BaseModel):
    doc_a_id: str
    doc_a_name: str
    doc_b_id: str
    doc_b_name: str
    dimensions: list[ComparisonDimension]
    model: str


InsightType = Literal["summary", "findings", "gaps", "followup", "verification"]


class InsightRequest(BaseModel):
    type: InsightType
    document_id: str = Field(..., min_length=1)
    claim: str | None = None


class InsightResponse(BaseModel):
    type: InsightType
    document_id: str
    document_name: str
    content: str
    citations: list[CitationOut]
    model: str
    metadata: dict[str, Any] = Field(default_factory=dict)

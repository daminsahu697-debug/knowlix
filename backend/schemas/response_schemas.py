"""Pydantic schemas for search, summaries, comparison, insights, and evaluation."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from schemas.chat_schemas import CitationOut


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
    top_k: int | None = Field(default=None, ge=1, le=25)


class SearchResponse(BaseModel):
    query: str
    results: list[CitationOut]


class SummarizeRequest(BaseModel):
    document_id: str = Field(..., min_length=1)


class SummarizeResponse(BaseModel):
    document_id: str
    document_name: str
    strategy: str
    sections: dict[str, str]
    content: str
    model: str


class CompareRequest(BaseModel):
    document_ids: list[str] = Field(..., min_length=2, max_length=5)


class ComparisonDimension(BaseModel):
    key: str
    title: str
    per_document: dict[str, str] = Field(default_factory=dict)
    summary: str = ""
    doc_a: str = ""
    doc_b: str = ""


class CompareResponse(BaseModel):
    documents: list[dict[str, str]]
    doc_a_id: str
    doc_a_name: str
    doc_b_id: str
    doc_b_name: str
    explanation: str
    dimensions: list[ComparisonDimension]
    sources_by_document: dict[str, list[CitationOut]] = Field(default_factory=dict)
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


class EvaluateRequest(BaseModel):
    top_k: int = Field(default=5, ge=1, le=10)
    live: bool = False

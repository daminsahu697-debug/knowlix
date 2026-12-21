"""Pydantic schemas for RAG chat, citations, verification, and conversations."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class CitationOut(BaseModel):
    source_index: int | None = None
    chunk_id: str
    document_id: str
    document_name: str
    filename: str | None = None
    page_number: int | None = None
    score: float
    passage: str


class VerificationOut(BaseModel):
    status: str
    citation_valid: bool
    invalid_references: list[str] = Field(default_factory=list)
    unsupported_claims: list[str] = Field(default_factory=list)
    explanation: str
    disclaimer: str


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    document_ids: list[str] = Field(default_factory=list)
    session_id: str | None = None
    conversation_id: str | None = None
    top_k: int | None = Field(default=None, ge=1, le=20)


class ChatResponse(BaseModel):
    session_id: str
    session_title: str
    answer: str
    citations: list[CitationOut]
    validated_citations: list[CitationOut] = Field(default_factory=list)
    insufficient_evidence: bool = False
    follow_up_questions: list[str] = Field(default_factory=list)
    verification: VerificationOut
    model: str


class ChatMessageOut(BaseModel):
    id: str
    role: str
    content: str
    citations: list[dict[str, Any]] = Field(default_factory=list)
    verification: dict[str, Any] | None = None
    follow_up_questions: list[str] = Field(default_factory=list)
    timestamp: str


class ConversationOut(BaseModel):
    id: str
    title: str
    selected_doc_ids: list[str] = Field(default_factory=list)
    created_at: str
    updated_at: str
    messages: list[ChatMessageOut] = Field(default_factory=list)

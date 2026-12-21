"""Evidence-grounded RAG chat and persisted conversation routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from database.document_store import delete_chat_session, get_chat_session, list_chat_sessions
from database.qdrant_client import QdrantServiceError
from schemas.chat_schemas import ChatRequest, ChatResponse, ConversationOut
from services.gemini_service import GeminiServiceError
from services.rag_service import run_rag_chat

router = APIRouter(tags=["chat"])


@router.post("/api/v1/chat", response_model=ChatResponse)
@router.post("/api/chat", response_model=ChatResponse, include_in_schema=False)
async def chat_endpoint(payload: ChatRequest) -> dict:
    """Run RAG retrieval, Gemini generation, citation validation, and groundedness check."""
    session_id = payload.conversation_id or payload.session_id
    try:
        return run_rag_chat(
            question=payload.question,
            document_ids=payload.document_ids,
            session_id=session_id,
            top_k=payload.top_k,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except QdrantServiceError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/api/v1/conversations", response_model=list[ConversationOut])
@router.get("/api/chat/sessions", response_model=list[ConversationOut], include_in_schema=False)
async def list_conversations_endpoint() -> list[dict]:
    """List persisted research chat conversations."""
    return list_chat_sessions()


@router.get("/api/v1/conversations/{conversation_id}", response_model=ConversationOut)
async def get_conversation_endpoint(conversation_id: str) -> dict:
    """Fetch a single persisted conversation and its message history."""
    convo = get_chat_session(conversation_id)
    if not convo:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return convo


@router.delete("/api/v1/conversations/{conversation_id}")
@router.delete("/api/chat/sessions/{conversation_id}", include_in_schema=False)
async def delete_conversation_endpoint(conversation_id: str) -> dict:
    """Delete a conversation and its messages."""
    if not delete_chat_session(conversation_id):
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"deleted": True, "id": conversation_id}

"""Conversational AI Assistant & User-Isolated Conversation History API."""

import json
import time
from typing import List
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.ai.assistant_service import assistant_service
from app.ai.gemini_client import janadrishti_ai
from app.auth.utils import get_citizen_user
from app.database import get_db
from app.models import AuditLog, Conversation, ConversationMessage, User
from app.schemas import (
    AssistantChatRequest,
    AssistantChatResponse,
    ConversationCreate,
    ConversationDetailResponse,
    ConversationMessageResponse,
    ConversationSummaryResponse,
    ConversationUpdate,
)
from app.security import enforce_rate_limit

router = APIRouter(prefix="/assistant", tags=["Conversational AI Assistant"])


def _serialize_message(m: ConversationMessage) -> ConversationMessageResponse:
    def _parse(val, default):
        if not val:
            return default
        try:
            return json.loads(val)
        except Exception:
            return default

    return ConversationMessageResponse(
        message_id=m.message_id,
        conversation_id=m.conversation_id,
        role=m.role,
        content=m.content,
        intent=m.intent,
        language=m.language or "en",
        sources=_parse(m.sources_json, []),
        actions=_parse(m.actions_json, []),
        suggested_followups=_parse(m.followups_json, []),
        metadata=_parse(m.metadata_json, None),
        created_at=m.created_at,
    )


@router.post("/chat", response_model=AssistantChatResponse, dependencies=[Depends(enforce_rate_limit)])
def chat_with_assistant(
    req: AssistantChatRequest,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    try:
        result = assistant_service.process_chat(
            db=db,
            user=current_user,
            message=req.message,
            conversation_id=req.conversation_id,
            language_preference=req.language_preference,
            ai_language=req.ai_language,
            use_web_search=req.use_web_search,
            citizen_details=req.citizen_details,
        )
        return result
    except PermissionError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this conversation.",
        )


@router.post("/chat/stream", dependencies=[Depends(enforce_rate_limit)])
def stream_chat_with_assistant(
    req: AssistantChatRequest,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    """Server-Sent Events streaming endpoint delivering text deltas followed by structured metadata."""
    try:
        result = assistant_service.process_chat(
            db=db,
            user=current_user,
            message=req.message,
            conversation_id=req.conversation_id,
            language_preference=req.language_preference,
            ai_language=req.ai_language,
            use_web_search=req.use_web_search,
            citizen_details=req.citizen_details,
        )
    except PermissionError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this conversation.",
        )

    def event_stream():
        text = result["message"] or ""
        # Stream smoothly in small chunks so frontend renders progressive typing reliably
        words = text.split(" ")
        chunk_size = 4
        for idx in range(0, len(words), chunk_size):
            piece = " ".join(words[idx:idx + chunk_size])
            if idx + chunk_size < len(words):
                piece += " "
            payload = json.dumps({"type": "delta", "text": piece}, ensure_ascii=False)
            yield f"data: {payload}\n\n"
            time.sleep(0.01)

        final_payload = json.dumps({"type": "done", "data": result}, ensure_ascii=False, default=str)
        yield f"data: {final_payload}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/conversations", response_model=List[ConversationSummaryResponse])
def list_conversations(
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    convs = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc(), Conversation.created_at.desc())
        .all()
    )
    return [
        ConversationSummaryResponse(
            conversation_id=c.conversation_id,
            title=c.title,
            language=c.language or "en",
            message_count=len(c.messages),
            created_at=c.created_at,
            updated_at=c.updated_at or c.created_at,
        )
        for c in convs
    ]


@router.post("/conversations", response_model=ConversationSummaryResponse)
def create_conversation(
    req: ConversationCreate,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    conv = assistant_service.get_or_create_conversation(
        db=db,
        user=current_user,
        conversation_id=None,
        initial_title=req.title or "New Conversation",
        language=req.language or current_user.language_preference or "en",
    )
    return ConversationSummaryResponse(
        conversation_id=conv.conversation_id,
        title=conv.title,
        language=conv.language or "en",
        message_count=0,
        created_at=conv.created_at,
        updated_at=conv.updated_at or conv.created_at,
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation_detail(
    conversation_id: str,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.conversation_id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return ConversationDetailResponse(
        conversation_id=conv.conversation_id,
        title=conv.title,
        language=conv.language or "en",
        created_at=conv.created_at,
        updated_at=conv.updated_at or conv.created_at,
        messages=[_serialize_message(m) for m in conv.messages],
    )


@router.patch("/conversations/{conversation_id}", response_model=ConversationSummaryResponse)
def rename_conversation(
    conversation_id: str,
    req: ConversationUpdate,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.conversation_id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    conv.title = req.title.strip()[:255]
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return ConversationSummaryResponse(
        conversation_id=conv.conversation_id,
        title=conv.title,
        language=conv.language or "en",
        message_count=len(conv.messages),
        created_at=conv.created_at,
        updated_at=conv.updated_at or conv.created_at,
    )


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.conversation_id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    db.delete(conv)
    db.add(AuditLog(user_id=current_user.id, action="DELETE_CONVERSATION"))
    db.commit()
    return {"message": "Conversation deleted successfully"}


_ALLOWED_AUDIO_MIMES = {
    "audio/webm",
    "audio/ogg",
    "audio/mp4",
    "audio/mpeg",
    "audio/wav",
    "audio/x-wav",
}


@router.post("/transcribe", dependencies=[Depends(enforce_rate_limit)])
async def transcribe_voice_snippet(
    audio: UploadFile = File(...),
    language: str = Form("en"),
    current_user: User = Depends(get_citizen_user),
):
    """Transient in-memory microphone fallback transcription when browser SpeechRecognition is blocked."""
    raw_mime = (audio.content_type or "audio/webm").split(";")[0].strip().lower()
    if raw_mime not in _ALLOWED_AUDIO_MIMES:
        raise HTTPException(status_code=400, detail="Unsupported audio format for transcription.")
    data = await audio.read()
    if not data:
        return {"transcript": "", "language": language}
    if len(data) > 4 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Audio snippet exceeds 4 MB limit.")
    try:
        transcript = janadrishti_ai.transcribe_audio(data, mime_type=raw_mime, language_hint=language)
        return {"transcript": transcript, "language": language}
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Voice fallback transcription service is temporarily unavailable. Please type your query directly.",
        )

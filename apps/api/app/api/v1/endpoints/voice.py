"""Voice Clone ingestion endpoints (Sprint 3)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import get_current_user_id
from app.repos.supabase_client import RepositoryError
from app.schemas.voice import (
    VoiceIngestRequest,
    VoiceIngestResponse,
    VoiceProfileResponse,
)
from app.services.factory import voice_ingest_service

router = APIRouter(prefix="/voice", tags=["voice"])


@router.post("/ingest", response_model=VoiceIngestResponse)
async def ingest_voice(
    payload: VoiceIngestRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> VoiceIngestResponse:
    """Ingest creator scripts/samples into the Brand Intelligence pipeline.

    Chunks content into hooks, body, CTA, and vocabulary segments,
    generates embeddings, and evolves the creator's brand voice.
    """
    # Validate individual script lengths.
    MAX_TEXT_LENGTH = 100_000
    for i, text in enumerate(payload.script_texts):
        if len(text) > MAX_TEXT_LENGTH:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Script {i + 1} exceeds maximum length of {MAX_TEXT_LENGTH} characters.",
            )
        if not text.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Script {i + 1} is empty.",
            )

    try:
        return await voice_ingest_service.ingest(
            user_id=user_id,
            script_texts=payload.script_texts,
            source_label=payload.source_label,
        )
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Voice ingestion is temporarily unavailable. Please try again.",
        ) from exc


@router.get("/profile", response_model=VoiceProfileResponse)
async def voice_profile(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> VoiceProfileResponse:
    """Return the current brand voice profile for the authenticated user."""
    try:
        voice = await voice_ingest_service.get_voice_profile(user_id=user_id)
        return VoiceProfileResponse(voice=voice)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Voice profile is temporarily unavailable.",
        ) from exc

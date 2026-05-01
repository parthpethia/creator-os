"""Audience Persona endpoints (Sprint 5)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import get_current_user_id
from app.repos.supabase_client import RepositoryError
from app.schemas.audience import (
    AudienceAnalyzeRequest,
    AudienceAnalyzeResponse,
    AudienceLatestResponse,
)
from app.services.factory import audience_engine

router = APIRouter(prefix="/audience", tags=["audience"])


@router.post("/analyze", response_model=AudienceAnalyzeResponse)
async def analyze_audience(
    payload: AudienceAnalyzeRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> AudienceAnalyzeResponse:
    """Analyze uploaded scripts + DNA + Voice to infer audience persona.

    Deterministic analysis — no LLM dependency.
    Returns persona with confidence score; < 50% = insufficient data.
    """
    del payload  # refresh flag reserved for future use
    try:
        persona, script_count, signals = await audience_engine.analyze(
            user_id=user_id,
        )
        return AudienceAnalyzeResponse(
            persona=persona,
            based_on_script_count=script_count,
            input_signals_used=signals,
        )
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Audience analysis is temporarily unavailable. Please try again.",
        ) from exc


@router.get("/latest", response_model=AudienceLatestResponse)
async def latest_audience(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> AudienceLatestResponse:
    """Return the current audience persona for the authenticated user."""
    try:
        persona = await audience_engine.get_latest(user_id=user_id)
        return AudienceLatestResponse(persona=persona)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Audience persona is temporarily unavailable.",
        ) from exc

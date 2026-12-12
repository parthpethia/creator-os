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
    AudiencePersonaOut,
    AudienceUpdateRequest,
)
from app.services.factory import audience_engine, audience_personas_repo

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


@router.patch("", response_model=AudiencePersonaOut)
@router.patch("/", response_model=AudiencePersonaOut, include_in_schema=False)
async def update_audience_persona(
    payload: AudienceUpdateRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> AudiencePersonaOut:
    """Allow creator to confirm or correct inferred audience hypotheses."""
    try:
        current = await audience_engine.get_latest(user_id=user_id)
        if not current:
            current = AudiencePersonaOut(user_id=user_id, is_hypothesis=False, inference_method="creator_confirmed")
        overrides = dict(current.creator_overrides or {})
        for field_name in (
            "name",
            "sophistication_level",
            "emotional_drivers",
            "pain_points",
            "aspiration_themes",
            "resonance_themes",
            "messaging_recommendations",
            "platforms",
        ):
            val = getattr(payload, field_name)
            if val is not None:
                setattr(current, field_name, val)
                overrides[field_name] = "creator_edited"
        current.creator_overrides = overrides
        current.is_hypothesis = False
        current.inference_method = "creator_confirmed"
        return await audience_personas_repo.upsert_default(user_id=user_id, persona=current)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to update audience persona right now.",
        ) from exc

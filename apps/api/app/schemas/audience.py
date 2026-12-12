"""Schemas for the Audience Persona Engine (Sprint 5).

Covers:
  • AudiencePersonaOut — full persona representation (maps to audience_personas table)
  • AudienceResonanceContext — lightweight context injected into script generation
  • Request / response wrappers for the /audience/* endpoints
"""

from __future__ import annotations

from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import EntityBase


# ---------------------------------------------------------------------------
# Sophistication taxonomy
# ---------------------------------------------------------------------------


class AudienceSophistication(str, Enum):
    """Audience knowledge level — inferred, never assumed."""

    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


# ---------------------------------------------------------------------------
# Core persona output
# ---------------------------------------------------------------------------


class AudiencePersonaOut(EntityBase):
    """Full audience persona representation.

    Maps to the `audience_personas` table using JSONB columns
    (psychographics, content_prefs) for structured sub-fields.
    """

    user_id: UUID
    name: str = "Primary Audience"
    sophistication_level: str = "intermediate"
    emotional_drivers: list[str] = Field(default_factory=list)
    pain_points: list[str] = Field(default_factory=list)
    aspiration_themes: list[str] = Field(default_factory=list)
    cta_psychology: dict = Field(default_factory=dict)
    resonance_themes: list[str] = Field(default_factory=list)
    messaging_recommendations: list[str] = Field(default_factory=list)
    platforms: list[str] = Field(default_factory=list)
    confidence_score: int = Field(
        default=0,
        ge=0,
        le=100,
        description="How confident CreatorOS is in this persona (0-100).",
    )
    is_hypothesis: bool = True
    inference_method: str = "deterministic_content_signal"
    creator_overrides: dict = Field(default_factory=dict)


class AudienceUpdateRequest(BaseModel):
    """Allow creator to correct or confirm audience persona hypotheses."""

    name: str | None = None
    sophistication_level: str | None = None
    emotional_drivers: list[str] | None = None
    pain_points: list[str] | None = None
    aspiration_themes: list[str] | None = None
    resonance_themes: list[str] | None = None
    messaging_recommendations: list[str] | None = None
    platforms: list[str] | None = None


# ---------------------------------------------------------------------------
# API request / response
# ---------------------------------------------------------------------------


class AudienceAnalyzeRequest(BaseModel):
    """Payload for POST /audience/analyze."""

    refresh: bool = True


class AudienceAnalyzeResponse(BaseModel):
    """Response from POST /audience/analyze."""

    persona: AudiencePersonaOut
    based_on_script_count: int
    input_signals_used: dict = Field(default_factory=dict)


class AudienceLatestResponse(BaseModel):
    """Response from GET /audience/latest."""

    persona: AudiencePersonaOut | None = None


# ---------------------------------------------------------------------------
# Script generation integration (Sprint 5)
# ---------------------------------------------------------------------------


class AudienceResonanceContext(BaseModel):
    """Lightweight audience context injected into script generation.

    Sits alongside VoiceContext to give the generation pipeline both
    *how* the creator speaks and *who* they speak to.
    """

    sophistication_level: str = ""
    primary_emotional_driver: str = ""
    resonance_themes: list[str] = Field(default_factory=list)
    cta_recommendation: str = ""
    audience_confidence: int = 0
    audience_available: bool = False

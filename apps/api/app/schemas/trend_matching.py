"""Trend-to-Creator Intelligence Matching schemas.

Sprint 7 — Phase 2: Personalized Creator Opportunity Engine.

Design principles:
  - TrendMatchOut exposes scoring dimensions with honest confidence levels.
  - TrendMatchExplanationOut provides deterministic, truthful reasoning.
  - No fabricated confidence percentages — low-data states are surfaced honestly.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TrendMatchOut(BaseModel):
    """A single trend-to-creator match with scoring and recommendation."""

    id: str
    user_id: str
    trend_signal_id: str
    creator_profile_id: str | None = None

    # Scoring dimensions (0–100)
    relevance_score: float = 0.0
    opportunity_score: float = 0.0
    saturation_score: float = 0.0
    dna_alignment_score: float = 0.0
    audience_alignment_score: float = 0.0

    # Explainability
    strategic_reason: str = ""
    recommended_content_format: str = ""
    confidence_level: str = "low"

    # Trend metadata (denormalized for display)
    trend_topic: str = ""
    trend_source: str = ""
    trend_score: float = 0.0
    trend_url: str | None = None
    trend_fetched_at: datetime | None = None

    match_metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None = None
    updated_at: datetime | None = None


class TrendMatchExplanationOut(BaseModel):
    """Detailed explanation of why a trend was recommended for a creator."""

    match_id: str
    trend_topic: str
    trend_source: str

    # Scoring breakdown
    relevance_score: float = 0.0
    opportunity_score: float = 0.0
    saturation_score: float = 0.0
    dna_alignment_score: float = 0.0
    audience_alignment_score: float = 0.0

    # Human-readable reasoning
    strategic_reason: str = ""
    recommended_content_format: str = ""
    confidence_level: str = "low"

    # Factor-level explanations
    niche_overlap_explanation: str = ""
    tone_compatibility_explanation: str = ""
    hook_alignment_explanation: str = ""
    audience_fit_explanation: str = ""
    format_rationale: str = ""
    saturation_warning: str = ""

    # Honesty signals
    insufficient_data_warnings: list[str] = Field(default_factory=list)


class TrendMatchRefreshResponse(BaseModel):
    """Response after triggering a trend-matching refresh."""

    status: str  # "completed", "partial", "failed", "no_data"
    matches_generated: int = 0
    matches_skipped_low_fit: int = 0
    trends_evaluated: int = 0
    creator_data_available: bool = False
    audience_data_available: bool = False
    confidence_summary: str = ""
    errors: list[str] = Field(default_factory=list)

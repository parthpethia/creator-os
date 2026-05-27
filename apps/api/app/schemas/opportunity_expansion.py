"""Strategic Opportunity Expansion schemas.

Sprint 7 — Phase 3: Strategic Opportunity Expansion Engine.

Design principles:
  - OpportunityExpansionOut exposes scoring with honest novelty/saturation signals.
  - OpportunityExpansionExplanationOut provides deterministic, truthful reasoning.
  - No fabricated strategic certainty — weak-DNA creators get low-confidence warnings.
  - Expansion types are constrained to the six canonical dimensions.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# ─────────────────────────────────────────────────────────────────────────────
# Expansion type enum (kept as literal for JSON serialization simplicity)
# ─────────────────────────────────────────────────────────────────────────────

EXPANSION_TYPES = [
    "contrarian",
    "authority",
    "storytelling",
    "tactical_breakdown",
    "audience_pain_point",
    "future_prediction",
]


class OpportunityExpansionOut(BaseModel):
    """A single strategic opportunity angle for a trend-creator match."""

    id: str
    trend_match_id: str
    user_id: str

    # Expansion identity
    expansion_type: str = ""
    angle_title: str = ""
    hook_angle: str = ""

    # Strategy
    strategic_positioning: str = ""
    differentiation_reason: str = ""
    recommended_cta: str = ""
    content_structure: dict[str, Any] = Field(default_factory=dict)

    # Scoring dimensions (0–100)
    novelty_score: float = 0.0
    saturation_risk: float = 0.0
    alignment_score: float = 0.0

    created_at: datetime | None = None


class OpportunityExpansionExplanationOut(BaseModel):
    """Detailed explanation of why a strategic angle is differentiated."""

    expansion_id: str
    trend_match_id: str
    expansion_type: str

    # Strategic reasoning
    angle_title: str = ""
    why_this_angle: str = ""
    differentiation_reason: str = ""
    strategic_positioning: str = ""

    # Scoring breakdown
    novelty_score: float = 0.0
    saturation_risk: float = 0.0
    alignment_score: float = 0.0

    # Creator-specific context
    dna_alignment_detail: str = ""
    audience_fit_detail: str = ""

    # Honesty signals
    confidence_level: str = "low"
    warnings: list[str] = Field(default_factory=list)


class OpportunityExpansionGenerateResponse(BaseModel):
    """Response after generating opportunity expansions for a trend match."""

    status: str  # "completed", "partial", "failed", "weak_dna"
    expansions_generated: int = 0
    generic_angles_filtered: int = 0
    low_novelty_detected: int = 0
    trend_match_id: str = ""
    confidence_level: str = "low"
    confidence_summary: str = ""
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)

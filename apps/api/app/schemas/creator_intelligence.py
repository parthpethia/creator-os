from datetime import datetime
from uuid import UUID
from typing import Any
from pydantic import BaseModel, Field

from app.schemas.common import EntityBase


class EvidenceOut(EntityBase):
    user_id: UUID
    source_type: str
    source_id: str
    metric: str
    metric_value: float
    baseline_value: float
    comparison_value: float | None = None
    relative_delta: float
    observation_count: int = 1
    time_window: str | None = None
    platform: str = "all"
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreatorPatternOut(EntityBase):
    user_id: UUID
    pattern_type: str
    pattern_key: str
    statement: str
    direction: str = "POSITIVE"
    strength: float = 1.0
    confidence: float = 0.5
    observation_count: int = 0
    status: str = "EMERGING"
    evidence_ids: list[UUID] = Field(default_factory=list)
    source_content_ids: list[str] = Field(default_factory=list)
    platform: str = "all"
    first_observed_at: datetime
    last_observed_at: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)


class LearningProposalOut(EntityBase):
    user_id: UUID
    pattern_id: UUID | None = None
    proposal_text: str
    suggested_action: str
    status: str = "PENDING"
    evidence_summary: dict[str, Any] = Field(default_factory=dict)
    reviewed_at: datetime | None = None


class IdeaFeedbackRequest(BaseModel):
    idea_id: str
    action: str  # SAVE | REJECT | NOT_MY_STYLE | ALREADY_COVERED | NOT_RELEVANT | TOO_DIFFICULT | MORE_LIKE_THIS | LESS_LIKE_THIS
    notes: str | None = None


class IdeaFeedbackOut(EntityBase):
    user_id: UUID
    idea_id: str
    action: str
    notes: str | None = None


class ContentAttributionRequest(BaseModel):
    generated_script_id: UUID
    attribution_method: str = "CREATOR_CONFIRMED"


class ExternalPublishRequest(BaseModel):
    script_id: UUID
    platform: str
    external_url: str
    platform_content_id: str | None = None


class CreatorLearningRunOut(EntityBase):
    user_id: UUID
    started_at: datetime
    completed_at: datetime | None = None
    observations_processed: int = 0
    patterns_created: int = 0
    patterns_updated: int = 0
    proposals_created: int = 0
    status: str = "RUNNING"
    error_message: str | None = None


class DNAIntelligenceOverview(BaseModel):
    has_profile: bool = False
    preferred_content_style: str | None = None
    declared_identity: dict[str, Any]
    observed_behavior: dict[str, Any]
    working_patterns: list[CreatorPatternOut]
    weak_patterns: list[CreatorPatternOut]
    emerging_patterns: list[CreatorPatternOut]
    active_strategy: list[dict[str, Any]]
    learning_proposals: list[LearningProposalOut]
    dna_confidence_score: int
    profile_version: int
    total_evidence_count: int
    recent_runs: list[CreatorLearningRunOut] = Field(default_factory=list)
    format_dna: dict[str, Any] = Field(default_factory=dict)
    confidence_breakdown: dict[str, Any] = Field(default_factory=dict)
    analysis_meta: dict[str, Any] = Field(default_factory=dict)
    dna_json: dict[str, Any] = Field(default_factory=dict)
    audience_hypothesis: dict[str, Any] | None = None
    has_profile: bool = False
    preferred_content_style: str | None = None
    dna_json: dict[str, Any] = Field(default_factory=dict)
    format_dna: dict[str, Any] = Field(default_factory=dict)
    confidence_breakdown: dict[str, Any] = Field(default_factory=dict)
    analysis_meta: dict[str, Any] = Field(default_factory=dict)
    audience_hypothesis: dict[str, Any] | None = None

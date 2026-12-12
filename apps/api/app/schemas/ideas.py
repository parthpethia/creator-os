from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import EntityBase


class IdeasGenerateRequest(BaseModel):
    count: int = 12
    goal: str | None = None
    platform: str | None = None
    niche: str | None = None
    content_style: str | None = None


class IdeaScoreBreakdown(BaseModel):
    creator_fit: int = 88
    audience_fit: int = 85
    trend_momentum: int = 80
    originality: int = 84
    execution_difficulty: int = 45
    overall_opportunity: int = 86


class IdeaOut(EntityBase):
    user_id: UUID
    topic_title: str
    hook_angle: str
    why_fits_dna: str
    creator_alignment_rationale: str
    recommended_format: str
    category: str
    strategic_goal: str
    strategic_value_score: int
    is_saved: bool = False
    scores: IdeaScoreBreakdown = IdeaScoreBreakdown()
    generation_source: str = "live"
    why_this_creator: str | None = None
    why_now: str | None = None
    supporting_evidence: list[dict] = []
    risks: list[str] = []
    novelty_score: int = 80
    creator_fit_score: int = 85
    evidence_strength: float = 1.0
    outcome_status: str = "GENERATED"
    is_experimental: bool = False
    target_audience: str | None = None


class IdeaSaveRequest(BaseModel):
    is_saved: bool = True


class CustomIdeaRequest(BaseModel):
    topic: str
    goal: str | None = "Growth"
    platform: str | None = "YouTube"
    format: str | None = "short-form"


class IdeasGenerateResponse(BaseModel):
    ideas: list[IdeaOut]
    best_next_move: IdeaOut | None = None

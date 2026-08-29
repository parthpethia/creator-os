from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import EntityBase


class IdeasGenerateRequest(BaseModel):
    count: int = 12
    goal: str | None = None
    platform: str | None = None
    niche: str | None = None
    content_style: str | None = None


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
    generation_source: str = "mock"


class IdeasGenerateResponse(BaseModel):
    ideas: list[IdeaOut]
    best_next_move: IdeaOut | None = None

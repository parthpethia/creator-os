from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import EntityBase


class DnaAnalyzeRequest(BaseModel):
    refresh: bool = True


class CreatorProfileOut(EntityBase):
    user_id: UUID
    tone: str
    hook_style: str
    hook_style_patterns: list[str]
    pacing: str
    cta_style: str
    content_pillars: list[str]
    strategic_strengths: list[str]
    opportunity_gaps: list[str]
    creator_rules_summary: list[str]
    confidence_score: int
    generation_source: str = "mock"


class DnaAnalyzeResponse(BaseModel):
    profile: CreatorProfileOut
    based_on_script_count: int


class DnaLatestResponse(BaseModel):
    profile: CreatorProfileOut | None = None

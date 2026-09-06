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
    brand_rules: list[str] = []
    avoid_words: list[str] = []
    preferred_words: list[str] = []
    confidence_score: int
    profile_version: int = 1
    generation_source: str = "live"


class CreatorProfileUpdateRequest(BaseModel):
    tone: str | None = None
    hook_style: str | None = None
    pacing: str | None = None
    cta_style: str | None = None
    content_pillars: list[str] | None = None
    creator_rules_summary: list[str] | None = None
    brand_rules: list[str] | None = None
    avoid_words: list[str] | None = None
    preferred_words: list[str] | None = None


class DnaAnalyzeResponse(BaseModel):
    profile: CreatorProfileOut
    based_on_script_count: int


class DnaLatestResponse(BaseModel):
    profile: CreatorProfileOut | None = None


class CreatorProfileVersionOut(BaseModel):
    version: int
    created_at: str
    profile: CreatorProfileOut


class DnaVersionsResponse(BaseModel):
    versions: list[CreatorProfileVersionOut]
    total: int


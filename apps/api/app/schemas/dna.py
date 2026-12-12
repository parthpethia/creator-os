from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import EntityBase


class DnaAnalyzeRequest(BaseModel):
    refresh: bool = True
    force: bool = False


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
    brand_rules: list[str] = Field(default_factory=list)
    avoid_words: list[str] = Field(default_factory=list)
    preferred_words: list[str] = Field(default_factory=list)
    confidence_score: int
    profile_version: int = 1
    generation_source: str = "live"
    preferred_content_style: str | None = None
    input_fingerprint: str | None = None
    analysis_version: str | None = None
    dna_json: dict[str, Any] = Field(default_factory=dict)
    format_dna: dict[str, Any] = Field(default_factory=dict)
    field_provenance: dict[str, str] = Field(default_factory=dict)
    confidence_breakdown: dict[str, Any] = Field(default_factory=dict)
    analysis_meta: dict[str, Any] = Field(default_factory=dict)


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
    preferred_content_style: str | None = None
    primary_niche: str | None = None
    target_audience: str | None = None
    creator_goals: list[str] | None = None
    topics_to_explore: list[str] | None = None
    topics_to_avoid: list[str] | None = None


class DnaAnalyzeResponse(BaseModel):
    profile: CreatorProfileOut
    based_on_script_count: int
    created_new_version: bool = True
    reused_existing: bool = False
    analysis_mode: str = "deterministic_fallback"


class DnaLatestResponse(BaseModel):
    profile: CreatorProfileOut | None = None


class CreatorProfileVersionOut(BaseModel):
    version: int
    created_at: str
    profile: CreatorProfileOut


class DnaVersionsResponse(BaseModel):
    versions: list[CreatorProfileVersionOut]
    total: int


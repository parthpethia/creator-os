from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.scripts import GeneratedScriptOut


class ComparisonVariantOut(BaseModel):
    id: UUID
    comparison_id: UUID
    generation_mode: Literal["baseline", "voice_only", "voice_audience", "performance_optimized"]
    generated_script_id: Optional[UUID] = None
    generation_duration_ms: Optional[int] = None
    predicted_reach_score: Optional[float] = None
    predicted_resonance_score: Optional[float] = None
    predicted_weighted_score: Optional[float] = None
    is_baseline_pure: bool = True
    baseline_purity_log: Optional[str] = None
    created_at: datetime
    
    script: Optional[GeneratedScriptOut] = None


class ComparisonOut(BaseModel):
    id: UUID
    user_id: UUID
    idea_id: UUID
    status: Literal["generating", "completed", "abandoned"]
    first_mode_viewed: Optional[str] = None
    last_mode_viewed: Optional[str] = None
    recommended_variant_id: Optional[UUID] = None
    recommendation_confidence: Optional[float] = None
    recommendation_reason: Optional[str] = None
    selected_variant_id: Optional[UUID] = None
    selection_reason: Optional[str] = None
    not_selected_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    variants: list[ComparisonVariantOut] = Field(default_factory=list)


class ComparisonGenerateRequest(BaseModel):
    idea_id: UUID
    selected_format: Literal["short-form", "long-form", "carousel", "thread"]
    pov_instruction: Optional[str] = None


class ComparisonActionRequest(BaseModel):
    action: Literal["select", "abandon", "view"]
    variant_id: Optional[UUID] = None
    selection_reason: Optional[str] = None
    not_selected_reason: Optional[str] = None
    first_mode_viewed: Optional[str] = None
    last_mode_viewed: Optional[str] = None


class ModePerformanceOut(BaseModel):
    mode: str
    times_recommended: int
    times_selected: int
    average_reach_score: float
    average_resonance_score: float


class SurpriseWinnerOut(BaseModel):
    comparison_id: UUID
    idea_id: UUID
    recommended_mode: str
    selected_mode: str
    selection_reason: Optional[str] = None
    created_at: datetime


class ComparativeIntelligenceStatsOut(BaseModel):
    total_comparisons: int
    completed_comparisons: int
    ai_vs_creator_match_rate: float
    surprise_winners: list[SurpriseWinnerOut]
    mode_performance: list[ModePerformanceOut]

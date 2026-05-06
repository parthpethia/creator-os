from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import EntityBase


class PerformanceSnapshotIn(BaseModel):
    generated_script_id: UUID
    snapshot_type: str = Field(description="day1|day7|day30|custom")
    creator_goal: str = Field(description="growth|authority|conversion|community")
    views: int = 0
    retention: float = 0.0
    saves: int = 0
    comments: int = 0
    ctr: float = 0.0
    shares: int = 0
    raw_payload: dict | None = None


class PerformanceSnapshotOut(EntityBase):
    user_id: UUID
    generated_script_id: UUID
    snapshot_type: str
    creator_goal: str
    views: int
    retention: float
    saves: int
    comments: int
    ctr: float
    shares: int
    reach_score: int
    resonance_score: int
    raw_payload: dict | None = None


class PerformanceIntelligenceOut(BaseModel):
    best_pattern: str
    worst_pattern: str
    winning_hooks: list[str]
    cta_insights: str
    audience_resonance_insights: str
    strategic_recommendations: list[str]
    confidence_score: int
    reach_score: int
    resonance_score: int
    insufficient_data: bool
    # Optional: only populated when comparative data exists.
    ai_win_rate: float | None = None
    baseline_win_rate: float | None = None
    surprise_winners_count: int | None = None


class PerformanceContext(BaseModel):
    best_performing_hook: str = ""
    best_performing_cta: str = ""
    performance_confidence: int = 0
    insufficient_data: bool = False
    
    # Sprint 6.5: AI vs Creator comparative intelligence
    ai_win_rate: float = 0.0
    baseline_win_rate: float = 0.0
    surprise_winners_count: int = 0

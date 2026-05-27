"""Normalized external performance metrics schema."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class Platform(str, Enum):
    TIKTOK = "tiktok"
    YOUTUBE_SHORTS = "youtube_shorts"
    INSTAGRAM_REELS = "instagram_reels"
    MANUAL = "manual"
    APPROVAL = "approval"
    INTERNAL = "internal"


class MetricSource(str, Enum):
    PLATFORM_API = "platform_api"
    CREATOR_MANUAL = "creator_manual"
    APPROVAL_BEHAVIOR = "approval_behavior"
    WEBHOOK = "webhook"


class NormalizedMetrics(BaseModel):
    """Cross-platform normalized engagement snapshot."""

    id: UUID = Field(default_factory=uuid4)
    platform: Platform
    source: MetricSource = MetricSource.PLATFORM_API
    workflow_run_id: UUID | None = None
    content_outcome_id: UUID | None = None
    creator_id: UUID | None = None
    impressions: int = 0
    views: int = 0
    watch_duration_ms: int = 0
    avg_watch_pct: float | None = None
    ctr: float | None = None
    shares: int = 0
    saves: int = 0
    comments: int = 0
    conversions: float = 0.0
    creator_edits: int = 0
    creator_rating: float | None = None
    approval_decision: str | None = None
    retention_curve: list[float] = Field(default_factory=list)
    engagement_rate: float | None = None
    snapshot_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_reconciled: bool = False
    raw: dict[str, Any] = Field(default_factory=dict)
    lineage: dict[str, Any] = Field(default_factory=dict)

    def engagement_score(self) -> float:
        """0–1 composite from normalized fields."""
        if self.views <= 0 and self.impressions <= 0:
            if self.creator_rating is not None:
                return max(0.0, min(1.0, self.creator_rating / 5.0))
            return 0.0
        base = self.views or self.impressions
        interactions = self.shares + self.saves + self.comments
        rate = interactions / max(base, 1)
        watch = (self.avg_watch_pct or 0.0) / 100.0 if self.avg_watch_pct else 0.0
        if self.retention_curve:
            watch = max(watch, sum(self.retention_curve) / len(self.retention_curve))
        ctr = self.ctr or 0.0
        score = 0.35 * min(1.0, rate * 20) + 0.35 * watch + 0.2 * min(1.0, ctr * 10)
        score += 0.1 * min(1.0, self.conversions)
        return max(0.0, min(1.0, score))


class IngestPayload(BaseModel):
    platform: Platform
    source: MetricSource = MetricSource.PLATFORM_API
    workflow_run_id: UUID | None = None
    content_outcome_id: UUID | None = None
    creator_id: UUID | None = None
    metrics: dict[str, Any] = Field(default_factory=dict)
    retention_curve: list[float] = Field(default_factory=list)
    approval: dict[str, Any] | None = None
    creator_feedback: dict[str, Any] | None = None
    snapshot_at: datetime | None = None
    reconcile_key: str | None = None

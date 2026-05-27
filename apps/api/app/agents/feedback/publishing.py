"""Publishing lifecycle: generate → approve → publish → metrics → reinforcement."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

from app.agents.feedback.schemas import NormalizedMetrics, Platform


class LifecycleStatus(str, Enum):
    GENERATED = "generated"
    APPROVED = "approved"
    PUBLISHED = "published"
    METRICS_PENDING = "metrics_pending"
    METRICS_COLLECTED = "metrics_collected"
    CLOSED = "closed"


@dataclass
class ContentOutcome:
    id: UUID
    workflow_run_id: UUID | None
    creator_id: UUID | None
    platform: Platform | None
    status: LifecycleStatus
    predicted_engagement: dict[str, Any] = field(default_factory=dict)
    actual_engagement: dict[str, Any] = field(default_factory=dict)
    publish_context: dict[str, Any] = field(default_factory=dict)
    trend_timing: dict[str, Any] = field(default_factory=dict)
    engagement_velocity: dict[str, Any] = field(default_factory=dict)
    attribution: dict[str, Any] = field(default_factory=dict)
    published_at: datetime | None = None
    metrics_collected_at: datetime | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "workflow_run_id": str(self.workflow_run_id) if self.workflow_run_id else None,
            "creator_id": str(self.creator_id) if self.creator_id else None,
            "platform": self.platform.value if self.platform else None,
            "lifecycle_status": self.status.value,
            "predicted_engagement": self.predicted_engagement,
            "actual_engagement": self.actual_engagement,
            "publish_context": self.publish_context,
            "trend_timing": self.trend_timing,
            "engagement_velocity": self.engagement_velocity,
            "attribution": self.attribution,
            "published_at": self.published_at.isoformat() if self.published_at else None,
            "metrics_collected_at": self.metrics_collected_at.isoformat() if self.metrics_collected_at else None,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


class PublishingPipeline:
    def __init__(self) -> None:
        self._outcomes: dict[UUID, ContentOutcome] = {}
        self._by_run: dict[UUID, UUID] = {}

    def register_generated(
        self,
        *,
        workflow_run_id: UUID,
        creator_id: UUID | None,
        predicted: dict[str, Any] | None = None,
        platform: Platform | None = None,
    ) -> ContentOutcome:
        if workflow_run_id in self._by_run:
            return self._outcomes[self._by_run[workflow_run_id]]
        outcome = ContentOutcome(
            id=uuid4(),
            workflow_run_id=workflow_run_id,
            creator_id=creator_id,
            platform=platform,
            status=LifecycleStatus.GENERATED,
            predicted_engagement=predicted or {},
        )
        self._outcomes[outcome.id] = outcome
        self._by_run[workflow_run_id] = outcome.id
        return outcome

    def mark_approved(self, workflow_run_id: UUID, approval: dict[str, Any] | None = None) -> ContentOutcome | None:
        outcome = self._get_by_run(workflow_run_id)
        if not outcome:
            return None
        outcome.status = LifecycleStatus.APPROVED
        outcome.publish_context["approval"] = approval or {}
        outcome.updated_at = datetime.now(timezone.utc)
        return outcome

    def mark_published(
        self,
        workflow_run_id: UUID,
        *,
        platform: Platform | None = None,
        trend_timing: dict[str, Any] | None = None,
    ) -> ContentOutcome | None:
        outcome = self._get_by_run(workflow_run_id)
        if not outcome:
            return None
        outcome.status = LifecycleStatus.PUBLISHED
        outcome.published_at = datetime.now(timezone.utc)
        if platform:
            outcome.platform = platform
        if trend_timing:
            outcome.trend_timing = trend_timing
        outcome.status = LifecycleStatus.METRICS_PENDING
        outcome.updated_at = datetime.now(timezone.utc)
        return outcome

    def attach_metrics(
        self,
        metrics: NormalizedMetrics,
        *,
        snapshot_id: UUID | None = None,
    ) -> ContentOutcome:
        outcome_id = metrics.content_outcome_id
        outcome: ContentOutcome | None = None
        if outcome_id and outcome_id in self._outcomes:
            outcome = self._outcomes[outcome_id]
        elif metrics.workflow_run_id:
            outcome = self._get_by_run(metrics.workflow_run_id)
            if outcome is None and metrics.workflow_run_id:
                outcome = self.register_generated(
                    workflow_run_id=metrics.workflow_run_id,
                    creator_id=metrics.creator_id,
                    platform=metrics.platform,
                )

        if outcome is None:
            outcome = ContentOutcome(
                id=uuid4(),
                workflow_run_id=metrics.workflow_run_id,
                creator_id=metrics.creator_id,
                platform=metrics.platform,
                status=LifecycleStatus.METRICS_COLLECTED,
            )
            self._outcomes[outcome.id] = outcome
            if metrics.workflow_run_id:
                self._by_run[metrics.workflow_run_id] = outcome.id

        score = metrics.engagement_score()
        outcome.actual_engagement = {
            "score": round(score, 4),
            "impressions": metrics.impressions,
            "views": metrics.views,
            "watch_duration_ms": metrics.watch_duration_ms,
            "ctr": metrics.ctr,
            "shares": metrics.shares,
            "saves": metrics.saves,
            "comments": metrics.comments,
            "conversions": metrics.conversions,
            "retention_curve": metrics.retention_curve,
            "snapshot_id": str(snapshot_id) if snapshot_id else None,
        }
        outcome.metrics_collected_at = datetime.now(timezone.utc)
        outcome.status = LifecycleStatus.METRICS_COLLECTED
        outcome.engagement_velocity = self._velocity(outcome)
        outcome.updated_at = datetime.now(timezone.utc)
        metrics.content_outcome_id = outcome.id
        return outcome

    def get(self, outcome_id: UUID) -> ContentOutcome | None:
        return self._outcomes.get(outcome_id)

    def list_for_creator(self, creator_id: UUID, limit: int = 50) -> list[dict[str, Any]]:
        items = [o for o in self._outcomes.values() if o.creator_id == creator_id]
        items.sort(key=lambda x: x.updated_at, reverse=True)
        return [o.to_dict() for o in items[:limit]]

    def _get_by_run(self, workflow_run_id: UUID) -> ContentOutcome | None:
        oid = self._by_run.get(workflow_run_id)
        return self._outcomes.get(oid) if oid else None

    @staticmethod
    def _velocity(outcome: ContentOutcome) -> dict[str, Any]:
        if not outcome.published_at or not outcome.metrics_collected_at:
            return {}
        hours = max(
            (outcome.metrics_collected_at - outcome.published_at).total_seconds() / 3600.0,
            0.25,
        )
        views = outcome.actual_engagement.get("views") or 0
        return {"views_per_hour": round(views / hours, 2), "window_hours": round(hours, 2)}


@lru_cache
def get_publishing_pipeline() -> PublishingPipeline:
    return PublishingPipeline()

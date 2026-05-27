"""In-process metric and outcome persistence (mirrors migration 00018)."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

from app.agents.feedback.schemas import NormalizedMetrics


@dataclass
class MetricSnapshot:
    id: UUID
    metrics: NormalizedMetrics
    reconcile_key: str | None
    recorded_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        m = self.metrics
        return {
            "id": str(self.id),
            "platform": m.platform.value,
            "workflow_run_id": str(m.workflow_run_id) if m.workflow_run_id else None,
            "content_outcome_id": str(m.content_outcome_id) if m.content_outcome_id else None,
            "creator_id": str(m.creator_id) if m.creator_id else None,
            "engagement_score": round(m.engagement_score(), 4),
            "impressions": m.impressions,
            "views": m.views,
            "is_reconciled": m.is_reconciled,
            "snapshot_at": m.snapshot_at.isoformat(),
            "recorded_at": self.recorded_at.isoformat(),
        }


class FeedbackStore:
    def __init__(self) -> None:
        self._snapshots: deque[MetricSnapshot] = deque(maxlen=5000)
        self._by_reconcile: dict[str, UUID] = {}
        self._pending_retries: deque[dict[str, Any]] = deque(maxlen=500)

    def save_snapshot(self, metrics: NormalizedMetrics, *, reconcile_key: str | None = None) -> MetricSnapshot:
        snap = MetricSnapshot(id=uuid4(), metrics=metrics, reconcile_key=reconcile_key)
        self._snapshots.append(snap)
        if reconcile_key:
            self._by_reconcile[reconcile_key] = snap.id
        return snap

    def reconcile(self, reconcile_key: str, updated: NormalizedMetrics) -> MetricSnapshot | None:
        prior_id = self._by_reconcile.get(reconcile_key)
        updated.is_reconciled = True
        snap = self.save_snapshot(updated, reconcile_key=reconcile_key)
        snap.metrics.lineage["reconciled_from"] = str(prior_id) if prior_id else None
        return snap

    def list_snapshots(
        self,
        *,
        workflow_run_id: UUID | None = None,
        content_outcome_id: UUID | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        items = list(self._snapshots)
        if workflow_run_id:
            items = [s for s in items if s.metrics.workflow_run_id == workflow_run_id]
        if content_outcome_id:
            items = [s for s in items if s.metrics.content_outcome_id == content_outcome_id]
        return [s.to_dict() for s in items[-limit:]]

    def queue_retry(self, payload: dict[str, Any], error: str) -> None:
        self._pending_retries.append(
            {
                "payload": payload,
                "error": error,
                "attempts": payload.get("_attempts", 0) + 1,
                "queued_at": datetime.now(timezone.utc).isoformat(),
            }
        )

    def drain_retries(self, max_items: int = 20) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        while self._pending_retries and len(out) < max_items:
            out.append(self._pending_retries.popleft())
        return out


@lru_cache
def get_feedback_store() -> FeedbackStore:
    return FeedbackStore()

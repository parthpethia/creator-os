"""Audience intelligence from engagement and retention signals."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

from app.agents.feedback.schemas import NormalizedMetrics


@dataclass
class AudienceProfile:
    id: UUID
    creator_id: UUID
    segments: list[dict[str, Any]] = field(default_factory=list)
    embedding_profile: dict[str, float] = field(default_factory=dict)
    retention_patterns: dict[str, Any] = field(default_factory=dict)
    engagement_clusters: list[dict[str, Any]] = field(default_factory=list)
    trend_affinity: dict[str, float] = field(default_factory=dict)
    adaptation_score: float = 0.5
    alignment_metrics: dict[str, Any] = field(default_factory=dict)
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "creator_id": str(self.creator_id),
            "segments": self.segments,
            "embedding_profile": self.embedding_profile,
            "retention_patterns": self.retention_patterns,
            "engagement_clusters": self.engagement_clusters,
            "trend_affinity": self.trend_affinity,
            "adaptation_score": round(self.adaptation_score, 4),
            "alignment_metrics": self.alignment_metrics,
            "updated_at": self.updated_at.isoformat(),
        }


class AudienceIntelligenceService:
    def __init__(self) -> None:
        self._profiles: dict[UUID, AudienceProfile] = {}

    def get_or_create(self, creator_id: UUID) -> AudienceProfile:
        if creator_id not in self._profiles:
            self._profiles[creator_id] = AudienceProfile(id=uuid4(), creator_id=creator_id)
        return self._profiles[creator_id]

    def get(self, creator_id: UUID) -> AudienceProfile | None:
        return self._profiles.get(creator_id)

    def ingest_engagement(self, creator_id: UUID, metrics: NormalizedMetrics) -> AudienceProfile:
        profile = self.get_or_create(creator_id)
        score = metrics.engagement_score()

        profile.embedding_profile["engagement"] = self._ema(profile.embedding_profile.get("engagement"), score)
        profile.embedding_profile["ctr"] = self._ema(profile.embedding_profile.get("ctr"), metrics.ctr or 0.0)
        profile.embedding_profile["retention"] = self._ema(
            profile.embedding_profile.get("retention"),
            self._retention_avg(metrics.retention_curve),
        )

        if metrics.retention_curve:
            profile.retention_patterns["last_curve"] = metrics.retention_curve
            profile.retention_patterns["drop_offs"] = self._drop_offs(metrics.retention_curve)

        cluster = self._cluster_label(metrics)
        profile.engagement_clusters.append(
            {"label": cluster, "score": round(score, 4), "at": datetime.now(timezone.utc).isoformat()}
        )
        profile.engagement_clusters = profile.engagement_clusters[-40:]

        trend = metrics.raw.get("trend") or metrics.lineage.get("trend")
        if trend:
            key = str(trend)
            profile.trend_affinity[key] = profile.trend_affinity.get(key, 0.5) * 0.8 + score * 0.2

        profile.segments = self._segment_model(profile)
        profile.adaptation_score = self._adaptation_score(profile)
        profile.alignment_metrics = {
            "content_audience_fit": round(
                (profile.embedding_profile.get("engagement", 0.5) + profile.embedding_profile.get("retention", 0.5))
                / 2,
                4,
            ),
            "platform": metrics.platform.value,
        }
        profile.updated_at = datetime.now(timezone.utc)
        return profile

    def insights(self, creator_id: UUID) -> dict[str, Any]:
        profile = self.get(creator_id)
        if not profile:
            return {"creator_id": str(creator_id), "status": "no_data"}
        top_trends = sorted(profile.trend_affinity.items(), key=lambda x: -x[1])[:5]
        return {
            "profile": profile.to_dict(),
            "top_trend_affinity": [{"trend": t, "score": s} for t, s in top_trends],
            "dominant_segment": profile.segments[0] if profile.segments else None,
        }

    @staticmethod
    def _ema(current: float | None, sample: float, alpha: float = 0.25) -> float:
        if current is None:
            return sample
        return current * (1 - alpha) + sample * alpha

    @staticmethod
    def _retention_avg(curve: list[float]) -> float:
        return sum(curve) / len(curve) if curve else 0.0

    @staticmethod
    def _drop_offs(curve: list[float]) -> list[int]:
        drops: list[int] = []
        for i in range(1, len(curve)):
            if curve[i - 1] - curve[i] > 0.12:
                drops.append(i)
        return drops

    @staticmethod
    def _cluster_label(metrics: NormalizedMetrics) -> str:
        if metrics.shares + metrics.saves > metrics.comments * 2:
            return "amplifiers"
        if metrics.avg_watch_pct and metrics.avg_watch_pct > 60:
            return "deep_watchers"
        if metrics.ctr and metrics.ctr > 0.08:
            return "clickers"
        return "casual_scroll"

    @staticmethod
    def _segment_model(profile: AudienceProfile) -> list[dict[str, Any]]:
        eng = profile.embedding_profile.get("engagement", 0.5)
        ret = profile.embedding_profile.get("retention", 0.5)
        return [
            {"name": "core", "weight": round(min(1.0, eng * 0.6 + ret * 0.4), 3)},
            {"name": "explore", "weight": round(max(0.0, 1.0 - eng), 3)},
        ]

    @staticmethod
    def _adaptation_score(profile: AudienceProfile) -> float:
        if len(profile.engagement_clusters) < 3:
            return 0.5
        recent = [c["score"] for c in profile.engagement_clusters[-5:]]
        delta = recent[-1] - recent[0]
        return max(0.0, min(1.0, 0.5 + delta))


@lru_cache
def get_audience_intelligence() -> AudienceIntelligenceService:
    return AudienceIntelligenceService()

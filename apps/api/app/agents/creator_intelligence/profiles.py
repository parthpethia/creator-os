"""Adaptive creator intelligence profiles from outcomes and feedback."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

from app.agents.feedback.schemas import NormalizedMetrics


@dataclass
class CreatorIntelligenceProfile:
    id: UUID
    creator_id: UUID
    preferences: dict[str, Any] = field(default_factory=dict)
    preference_graph: dict[str, list[str]] = field(default_factory=dict)
    evolution_history: list[dict[str, Any]] = field(default_factory=list)
    platform_strengths: dict[str, float] = field(default_factory=dict)
    strategy_adaptation: dict[str, Any] = field(default_factory=dict)
    similarity_cluster: str | None = None
    version: int = 1
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "creator_id": str(self.creator_id),
            "preferences": self.preferences,
            "preference_graph": self.preference_graph,
            "evolution_history": self.evolution_history[-25:],
            "platform_strengths": self.platform_strengths,
            "strategy_adaptation": self.strategy_adaptation,
            "similarity_cluster": self.similarity_cluster,
            "version": self.version,
            "updated_at": self.updated_at.isoformat(),
        }


class CreatorIntelligenceService:
    def __init__(self) -> None:
        self._profiles: dict[UUID, CreatorIntelligenceProfile] = {}

    def get_or_create(self, creator_id: UUID) -> CreatorIntelligenceProfile:
        if creator_id not in self._profiles:
            cluster = f"cluster_{abs(hash(str(creator_id))) % 8}"
            self._profiles[creator_id] = CreatorIntelligenceProfile(
                id=uuid4(),
                creator_id=creator_id,
                similarity_cluster=cluster,
            )
        return self._profiles[creator_id]

    def get(self, creator_id: UUID) -> CreatorIntelligenceProfile | None:
        return self._profiles.get(creator_id)

    def ingest_signals(self, creator_id: UUID, metrics: NormalizedMetrics) -> CreatorIntelligenceProfile:
        profile = self.get_or_create(creator_id)
        score = metrics.engagement_score()
        platform = metrics.platform.value

        prev = profile.platform_strengths.get(platform, 0.5)
        profile.platform_strengths[platform] = prev * 0.85 + score * 0.15

        if metrics.approval_decision:
            approvals = profile.preferences.setdefault("approval_patterns", {"approved": 0, "rejected": 0})
            key = "approved" if metrics.approval_decision.upper() in ("APPROVED", "ACCEPT") else "rejected"
            approvals[key] = int(approvals.get(key, 0)) + 1

        if metrics.creator_rating is not None:
            profile.preferences["avg_creator_rating"] = self._ema(
                profile.preferences.get("avg_creator_rating"), metrics.creator_rating / 5.0
            )

        if metrics.creator_edits:
            profile.preferences["edit_intensity"] = self._ema(
                profile.preferences.get("edit_intensity"), min(1.0, metrics.creator_edits / 5.0)
            )

        hook = metrics.raw.get("hook_style") or metrics.lineage.get("hook_style")
        if hook:
            self._link_preference(profile, "hooks", str(hook))

        topic = metrics.raw.get("topic") or metrics.lineage.get("topic")
        if topic:
            self._link_preference(profile, "topics", str(topic))

        profile.evolution_history.append(
            {
                "at": datetime.now(timezone.utc).isoformat(),
                "platform": platform,
                "engagement_score": round(score, 4),
                "source": metrics.source.value,
            }
        )
        profile.version += 1
        profile.updated_at = datetime.now(timezone.utc)
        profile.strategy_adaptation = self._adapt_strategy_hints(profile)
        return profile

    def record_workflow_preferences(self, creator_id: UUID, run_output: dict[str, Any]) -> None:
        profile = self.get_or_create(creator_id)
        script = (run_output.get("script") or {}) if isinstance(run_output, dict) else {}
        hook = script.get("hook") if isinstance(script, dict) else None
        if isinstance(hook, dict) and hook.get("text"):
            tone = "question" if "?" in hook["text"] else "statement"
            self._link_preference(profile, "tone", tone)
            profile.preferences.setdefault("preferred_hooks", []).append(hook["text"][:120])
            profile.preferences["preferred_hooks"] = profile.preferences["preferred_hooks"][-20:]

    @staticmethod
    def _link_preference(profile: CreatorIntelligenceProfile, category: str, value: str) -> None:
        graph = profile.preference_graph.setdefault(category, [])
        if value not in graph:
            graph.append(value)
        graph[:] = graph[-30:]

    @staticmethod
    def _ema(current: float | None, sample: float, alpha: float = 0.2) -> float:
        if current is None:
            return sample
        return current * (1 - alpha) + sample * alpha

    @staticmethod
    def _adapt_strategy_hints(profile: CreatorIntelligenceProfile) -> dict[str, Any]:
        strengths = profile.platform_strengths
        best_platform = max(strengths, key=strengths.get) if strengths else None
        edit = profile.preferences.get("edit_intensity") or 0.0
        return {
            "favor_platform": best_platform,
            "review_depth": "deep" if edit > 0.5 else "standard",
            "memory_weight_boost": 0.05 if edit > 0.4 else 0.0,
        }

    def similar_creators(self, creator_id: UUID) -> list[str]:
        profile = self.get(creator_id)
        if not profile or not profile.similarity_cluster:
            return []
        return [
            str(cid)
            for cid, p in self._profiles.items()
            if p.similarity_cluster == profile.similarity_cluster and cid != creator_id
        ][:10]


@lru_cache
def get_creator_intelligence() -> CreatorIntelligenceService:
    return CreatorIntelligenceService()

"""Outcome-grounded reinforcement on top of execution rewards."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

from app.agents.feedback.schemas import NormalizedMetrics
from app.agents.optimization.reinforcement import ReinforcementEvent, get_reinforcement_engine
from app.agents.optimization.scoring import ExecutionScoreBreakdown


@dataclass
class ReinforcementUpdate:
    id: UUID
    workflow_run_id: UUID | None
    strategy_id: UUID | None
    content_outcome_id: UUID | None
    reward: float
    penalty: float
    confidence: float
    confidence_decay: float
    attribution: dict[str, Any]
    signals: dict[str, Any]
    delayed: bool
    processed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "workflow_run_id": str(self.workflow_run_id) if self.workflow_run_id else None,
            "strategy_id": str(self.strategy_id) if self.strategy_id else None,
            "content_outcome_id": str(self.content_outcome_id) if self.content_outcome_id else None,
            "reward": round(self.reward, 4),
            "penalty": round(self.penalty, 4),
            "confidence": round(self.confidence, 4),
            "confidence_decay": round(self.confidence_decay, 4),
            "attribution": self.attribution,
            "signals": self.signals,
            "delayed": self.delayed,
            "processed_at": self.processed_at.isoformat(),
        }


@dataclass
class _DelayedReward:
    due_at: datetime
    metrics: NormalizedMetrics
    outcome_id: UUID
    strategy_id: UUID | None


class OutcomeReinforcementEngine:
    """Blends internal execution scores with external engagement signals."""

    def __init__(self) -> None:
        self._updates: deque[ReinforcementUpdate] = deque(maxlen=3000)
        self._delayed: deque[_DelayedReward] = deque(maxlen=500)
        self._strategy_long_term: dict[str, list[float]] = {}
        self._creator_weights: dict[str, float] = {}

    def apply_external_metrics(
        self,
        metrics: NormalizedMetrics,
        *,
        outcome_id: UUID,
        strategy_id: UUID | None = None,
        delay_hours: float | None = None,
    ) -> dict[str, Any]:
        if delay_hours and delay_hours > 0:
            self._delayed.append(
                _DelayedReward(
                    due_at=datetime.now(timezone.utc) + timedelta(hours=delay_hours),
                    metrics=metrics,
                    outcome_id=outcome_id,
                    strategy_id=strategy_id,
                )
            )
            return {"status": "delayed", "due_in_hours": delay_hours}

        update = self._compute_update(metrics, outcome_id=outcome_id, strategy_id=strategy_id)
        self._updates.append(update)
        self._apply_to_strategy(update)
        return update.to_dict()

    def process_delayed_rewards(self) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        processed = 0
        remaining: deque[_DelayedReward] = deque()
        while self._delayed:
            item = self._delayed.popleft()
            if item.due_at > now:
                remaining.append(item)
                continue
            update = self._compute_update(
                item.metrics,
                outcome_id=item.outcome_id,
                strategy_id=item.strategy_id,
                delayed=True,
            )
            self._updates.append(update)
            self._apply_to_strategy(update)
            processed += 1
        self._delayed = remaining
        return {"processed": processed, "pending": len(self._delayed)}

    def _compute_update(
        self,
        metrics: NormalizedMetrics,
        *,
        outcome_id: UUID,
        strategy_id: UUID | None,
        delayed: bool = False,
    ) -> ReinforcementUpdate:
        engagement = metrics.engagement_score()
        quality_bias = 0.0
        if metrics.creator_rating is not None:
            quality_bias = metrics.creator_rating / 5.0
        elif metrics.approval_decision:
            quality_bias = 0.85 if metrics.approval_decision.upper() in ("APPROVED", "ACCEPT") else 0.35

        creator_key = str(metrics.creator_id) if metrics.creator_id else "global"
        creator_weight = self._creator_weights.get(creator_key, 1.0)
        trend_lifecycle = float(metrics.raw.get("trend_lifecycle_weight") or metrics.lineage.get("trend_weight") or 1.0)

        blended = self._balance_quality_engagement(engagement, quality_bias)
        reward = blended * creator_weight * min(1.2, trend_lifecycle)
        penalty = 0.0
        if engagement < 0.25 and metrics.views > 100:
            penalty += 0.15
        if metrics.creator_edits > 3:
            penalty += 0.05

        from app.agents.governance.learning_governance import get_learning_governance

        gov = get_learning_governance()
        safe = gov.reinforcement_safety_score(reward, quality_bias, engagement)
        if safe < 0.5:
            reward *= safe
            penalty += 0.1

        age_days = max(0.0, (datetime.now(timezone.utc) - metrics.snapshot_at).total_seconds() / 86400.0)
        confidence_decay = max(0.35, 1.0 - age_days * 0.02)
        confidence = min(1.0, 0.45 + engagement * 0.4 + (quality_bias * 0.15)) * confidence_decay

        attribution = self._attribute_outcome(metrics, engagement, quality_bias)

        evt = ReinforcementEvent(
            id=uuid4(),
            workflow_run_id=metrics.workflow_run_id,
            strategy_id=strategy_id,
            reward=reward,
            penalty=penalty,
            confidence=confidence,
            window_label="external_outcome",
            signals={
                "engagement_score": engagement,
                "quality_bias": quality_bias,
                "content_outcome_id": str(outcome_id),
                "platform": metrics.platform.value,
                **attribution,
            },
        )
        get_reinforcement_engine().append_event(evt)

        if strategy_id:
            key = str(strategy_id)
            self._strategy_long_term.setdefault(key, []).append(reward - penalty)
            if len(self._strategy_long_term[key]) > 200:
                self._strategy_long_term[key] = self._strategy_long_term[key][-200:]

        return ReinforcementUpdate(
            id=uuid4(),
            workflow_run_id=metrics.workflow_run_id,
            strategy_id=strategy_id,
            content_outcome_id=outcome_id,
            reward=reward,
            penalty=penalty,
            confidence=confidence,
            confidence_decay=confidence_decay,
            attribution=attribution,
            signals=evt.signals,
            delayed=delayed,
        )

    def reinforce_from_execution(
        self,
        run: Any,
        breakdown: ExecutionScoreBreakdown,
        strategy_id: UUID | None,
    ) -> ReinforcementUpdate | None:
        """Hook when run completes — registers predicted engagement baseline."""
        final = run.final_output or {}
        predicted = {
            "engagement_score": (final.get("engagement") or {}).get("engagement_score")
            if isinstance(final.get("engagement"), dict)
            else None,
            "virality_score": (final.get("virality") or {}).get("virality_score")
            if isinstance(final.get("virality"), dict)
            else None,
            "overall_score": (final.get("review") or {}).get("overall_score")
            if isinstance(final.get("review"), dict)
            else None,
        }
        from app.agents.feedback.publishing import get_publishing_pipeline

        pipeline = get_publishing_pipeline()
        outcome = pipeline.register_generated(
            workflow_run_id=run.id,
            creator_id=run.creator_id,
            predicted=predicted,
        )
        outcome.predicted_engagement = {k: v for k, v in predicted.items() if v is not None}
        return None

    @staticmethod
    def _balance_quality_engagement(engagement: float, quality: float) -> float:
        if quality <= 0:
            return engagement
        return engagement * 0.65 + quality * 0.35

    @staticmethod
    def _attribute_outcome(metrics: NormalizedMetrics, engagement: float, quality: float) -> dict[str, Any]:
        drivers: list[str] = []
        if metrics.retention_curve:
            drivers.append("retention")
        if metrics.ctr and metrics.ctr > 0.05:
            drivers.append("ctr")
        if metrics.shares + metrics.saves > metrics.comments:
            drivers.append("amplification")
        if quality > engagement:
            drivers.append("creator_quality")
        elif engagement > quality:
            drivers.append("audience_engagement")
        return {
            "primary_drivers": drivers,
            "engagement": round(engagement, 4),
            "quality": round(quality, 4),
        }

    def _apply_to_strategy(self, update: ReinforcementUpdate) -> None:
        if not update.strategy_id:
            return
        from app.agents.optimization.strategy_engine import get_strategy_engine

        engine = get_strategy_engine()
        strat = engine.get(update.strategy_id)
        if not strat:
            return
        evt = ReinforcementEvent(
            id=update.id,
            workflow_run_id=update.workflow_run_id,
            strategy_id=update.strategy_id,
            reward=update.reward,
            penalty=update.penalty,
            confidence=update.confidence,
            window_label="external_outcome",
            signals=update.signals,
        )
        strat.effectiveness_score = get_reinforcement_engine().strategy_reinforcement_update(
            strat.effectiveness_score,
            strat.sample_size,
            evt,
            learning_rate=0.06 * update.confidence_decay,
        )
        strat.sample_size += 1

    def set_creator_weight(self, creator_id: UUID, weight: float) -> None:
        self._creator_weights[str(creator_id)] = max(0.5, min(1.5, weight))

    def long_term_strategy_score(self, strategy_id: UUID) -> dict[str, Any]:
        vals = self._strategy_long_term.get(str(strategy_id), [])
        if not vals:
            return {"sample_size": 0}
        return {
            "sample_size": len(vals),
            "avg_net": sum(vals) / len(vals),
            "stability": 1.0 - (max(vals) - min(vals)) if len(vals) > 1 else 1.0,
        }

    def list_updates(self, limit: int = 100) -> list[dict[str, Any]]:
        return [u.to_dict() for u in list(self._updates)[-limit:]]


@lru_cache
def get_outcome_reinforcement() -> OutcomeReinforcementEngine:
    return OutcomeReinforcementEngine()

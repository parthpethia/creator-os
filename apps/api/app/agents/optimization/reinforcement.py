"""Reinforcement-style feedback from persisted execution outcomes."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

from app.agents.optimization.scoring import ExecutionScoreBreakdown, score_execution


@dataclass
class ReinforcementEvent:
    id: UUID
    workflow_run_id: UUID | None
    strategy_id: UUID | None
    reward: float
    penalty: float
    confidence: float
    window_label: str
    signals: dict[str, Any]
    recorded_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "workflow_run_id": str(self.workflow_run_id) if self.workflow_run_id else None,
            "strategy_id": str(self.strategy_id) if self.strategy_id else None,
            "reward": round(self.reward, 4),
            "penalty": round(self.penalty, 4),
            "confidence": round(self.confidence, 4),
            "window_label": self.window_label,
            "signals": self.signals,
            "recorded_at": self.recorded_at.isoformat(),
        }


class ReinforcementEngine:
    """Adaptive reward calculation with weighted historical windows."""

    def __init__(self, window_size: int = 120) -> None:
        self._events: deque[ReinforcementEvent] = deque(maxlen=2000)
        self._window_size = window_size

    def compute_reward(
        self,
        breakdown: ExecutionScoreBreakdown,
        *,
        extra_signals: dict[str, Any] | None = None,
    ) -> tuple[float, float, float]:
        signals = extra_signals or {}
        penalty = 0.0
        if breakdown.success < 0.5:
            penalty += 0.35
        if breakdown.revision_penalty < 0.6:
            penalty += 0.15
        if signals.get("policy_denied"):
            penalty += 0.2

        reward = breakdown.composite
        if signals.get("creator_rating") is not None:
            try:
                rating = float(signals["creator_rating"]) / 5.0
                reward = reward * 0.7 + rating * 0.3
            except (TypeError, ValueError):
                pass

        confidence = min(1.0, 0.4 + breakdown.success * 0.3 + breakdown.quality * 0.3)
        return reward, penalty, confidence

    def record_from_run(
        self,
        run: Any,
        *,
        strategy_id: UUID | None,
        breakdown: ExecutionScoreBreakdown,
        tool_success_rate: float | None = None,
    ) -> ReinforcementEvent:
        memory_score = None
        for event in reversed(run.events):
            if event.event_type == "memory_retrieved":
                memory_score = event.data.get("influence_score")
                break

        extra = {
            "tool_success_rate": tool_success_rate,
            "memory_influence_score": memory_score,
        }
        if run.final_output:
            meta = (run.final_output or {}).get("metadata") or {}
            if "creator_rating" in meta:
                extra["creator_rating"] = meta["creator_rating"]

        reward, penalty, confidence = self.compute_reward(breakdown, extra_signals=extra)
        evt = ReinforcementEvent(
            id=uuid4(),
            workflow_run_id=run.id,
            strategy_id=strategy_id,
            reward=reward,
            penalty=penalty,
            confidence=confidence,
            window_label="rolling_30",
            signals={
                **breakdown.to_dict(),
                **{k: v for k, v in extra.items() if v is not None},
                "outcome": run.state.value if hasattr(run.state, "value") else str(run.state),
            },
        )
        self._events.append(evt)
        return evt

    def strategy_reinforcement_update(
        self,
        current_score: float,
        sample_size: int,
        event: ReinforcementEvent,
        *,
        learning_rate: float = 0.08,
    ) -> float:
        net = event.reward - event.penalty
        weight = learning_rate * event.confidence
        if sample_size < 5:
            weight *= 1.5
        updated = current_score * (1 - weight) + net * weight
        return max(0.0, min(1.0, updated))

    def recent_trends(self, limit: int = 50) -> dict[str, Any]:
        window = list(self._events)[-limit:]
        if not window:
            return {"sample_size": 0}
        rewards = [e.reward for e in window]
        penalties = [e.penalty for e in window]
        return {
            "sample_size": len(window),
            "avg_reward": sum(rewards) / len(rewards),
            "avg_penalty": sum(penalties) / len(penalties),
            "avg_net": sum(r - p for r, p in zip(rewards, penalties)) / len(window),
            "avg_confidence": sum(e.confidence for e in window) / len(window),
        }

    def list_events(self, limit: int = 100) -> list[dict[str, Any]]:
        return [e.to_dict() for e in list(self._events)[-limit:]]

    def append_event(self, event: ReinforcementEvent) -> None:
        self._events.append(event)

    def score_run_for_reinforcement(self, run: Any) -> ExecutionScoreBreakdown:
        duration_ms = 0.0
        if run.started_at and run.completed_at:
            duration_ms = (run.completed_at - run.started_at).total_seconds() * 1000
        review = (run.final_output or {}).get("review") or {}
        overall = review.get("overall_score") if isinstance(review, dict) else None
        approval = run.last_verdict.decision.value if run.last_verdict else None
        return score_execution(
            outcome=run.state.value if hasattr(run.state, "value") else str(run.state),
            overall_score=float(overall) if overall is not None else None,
            revision_count=run.revision_count,
            cost_usd=float(run.budget.cost_used),
            duration_ms=duration_ms,
            max_cost_usd=float(run.budget.max_cost_usd),
            approval_decision=approval,
        )


@lru_cache
def get_reinforcement_engine() -> ReinforcementEngine:
    return ReinforcementEngine()

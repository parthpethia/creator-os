"""Controlled A/B workflow experimentation."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

from app.agents.optimization.scoring import ExecutionScoreBreakdown, compare_strategy_scores
from app.agents.optimization.strategy_engine import get_strategy_engine


class ExperimentStatus(str, Enum):
    DRAFT = "draft"
    RUNNING = "running"
    COMPLETED = "completed"
    ROLLED_BACK = "rolled_back"
    PROMOTED = "promoted"


@dataclass
class StrategyExperiment:
    id: UUID
    name: str
    status: ExperimentStatus
    baseline_strategy_id: UUID
    challenger_strategy_id: UUID
    isolation_key: str
    confidence_threshold: float = 0.95
    min_sample_size: int = 10
    rollout_percent: float = 0.1
    baseline_scores: list[float] = field(default_factory=list)
    challenger_scores: list[float] = field(default_factory=list)
    lineage: dict[str, Any] = field(default_factory=dict)
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "name": self.name,
            "status": self.status.value,
            "baseline_strategy_id": str(self.baseline_strategy_id),
            "challenger_strategy_id": str(self.challenger_strategy_id),
            "isolation_key": self.isolation_key,
            "confidence_threshold": self.confidence_threshold,
            "min_sample_size": self.min_sample_size,
            "rollout_percent": self.rollout_percent,
            "results": self._results_summary(),
            "lineage": self.lineage,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "created_at": self.created_at.isoformat(),
        }

    def _results_summary(self) -> dict[str, Any]:
        def avg(xs: list[float]) -> float | None:
            return sum(xs) / len(xs) if xs else None

        return {
            "baseline_samples": len(self.baseline_scores),
            "challenger_samples": len(self.challenger_scores),
            "baseline_avg": avg(self.baseline_scores),
            "challenger_avg": avg(self.challenger_scores),
        }


class ExperimentManager:
    def __init__(self) -> None:
        self._experiments: dict[UUID, StrategyExperiment] = {}

    def start(
        self,
        *,
        name: str,
        baseline_strategy_id: UUID,
        challenger_strategy_id: UUID | None = None,
        rollout_percent: float = 0.1,
        min_sample_size: int = 10,
        confidence_threshold: float = 0.95,
    ) -> StrategyExperiment:
        engine = get_strategy_engine()
        baseline = engine.get(baseline_strategy_id)
        if not baseline:
            raise ValueError("Baseline strategy not found")
        challenger_id = challenger_strategy_id
        if challenger_id is None:
            challenger = engine.generate_challenger(baseline_strategy_id)
            if not challenger:
                raise ValueError("Could not generate challenger")
            challenger_id = challenger.id

        exp = StrategyExperiment(
            id=uuid4(),
            name=name,
            status=ExperimentStatus.RUNNING,
            baseline_strategy_id=baseline_strategy_id,
            challenger_strategy_id=challenger_id,
            isolation_key=f"exp_{uuid4().hex[:12]}",
            rollout_percent=max(0.0, min(1.0, rollout_percent)),
            min_sample_size=min_sample_size,
            confidence_threshold=confidence_threshold,
            started_at=datetime.now(timezone.utc),
            lineage={"baseline_slug": baseline.slug},
        )
        self._experiments[exp.id] = exp
        return exp

    def assign_for_context(self, context: dict[str, Any]) -> dict[str, Any] | None:
        running = [e for e in self._experiments.values() if e.status == ExperimentStatus.RUNNING]
        if not running:
            return None
        exp = running[-1]
        creator_key = str(context.get("creator_id") or context.get("tenant_id") or "anon")
        bucket = abs(hash(f"{exp.isolation_key}:{creator_key}")) % 100
        use_challenger = bucket < int(exp.rollout_percent * 100)
        strategy_id = exp.challenger_strategy_id if use_challenger else exp.baseline_strategy_id
        return {
            "experiment_id": str(exp.id),
            "strategy_id": str(strategy_id),
            "arm": "challenger" if use_challenger else "baseline",
        }

    def record_outcome(
        self,
        experiment_id: UUID,
        arm: str,
        breakdown: ExecutionScoreBreakdown,
    ) -> StrategyExperiment | None:
        exp = self._experiments.get(experiment_id)
        if not exp or exp.status != ExperimentStatus.RUNNING:
            return None
        if arm == "challenger":
            exp.challenger_scores.append(breakdown.composite)
        else:
            exp.baseline_scores.append(breakdown.composite)
        self._maybe_finalize(exp)
        return exp

    def _maybe_finalize(self, exp: StrategyExperiment) -> None:
        if len(exp.baseline_scores) < exp.min_sample_size or len(exp.challenger_scores) < exp.min_sample_size:
            return
        base_avg = sum(exp.baseline_scores) / len(exp.baseline_scores)
        ch_avg = sum(exp.challenger_scores) / len(exp.challenger_scores)
        delta = ch_avg - base_avg
        engine = get_strategy_engine()
        if delta > 0.03:
            exp.status = ExperimentStatus.PROMOTED
            challenger = engine.get(exp.challenger_strategy_id)
            if challenger:
                from app.agents.optimization.execution_strategy import StrategyStatus

                challenger.status = StrategyStatus.ACTIVE
                baseline = engine.get(exp.baseline_strategy_id)
                if baseline:
                    from app.agents.optimization.execution_strategy import StrategyStatus as SS

                    baseline.status = SS.ARCHIVED
        elif delta < -0.03:
            exp.status = ExperimentStatus.ROLLED_BACK
            challenger = engine.get(exp.challenger_strategy_id)
            if challenger:
                from app.agents.optimization.execution_strategy import StrategyStatus

                challenger.status = StrategyStatus.ARCHIVED
        else:
            exp.status = ExperimentStatus.COMPLETED
        exp.completed_at = datetime.now(timezone.utc)

    def list_experiments(self, limit: int = 50) -> list[dict[str, Any]]:
        items = sorted(self._experiments.values(), key=lambda e: e.created_at, reverse=True)
        return [e.to_dict() for e in items[:limit]]

    def get(self, experiment_id: UUID) -> StrategyExperiment | None:
        return self._experiments.get(experiment_id)

    def tournament_compare(
        self,
        baseline_id: UUID,
        challenger_id: UUID,
        score_baseline: ExecutionScoreBreakdown,
        score_challenger: ExecutionScoreBreakdown,
    ) -> dict[str, Any]:
        return get_strategy_engine().compare(baseline_id, challenger_id, score_baseline, score_challenger)


@lru_cache
def get_experiment_manager() -> ExperimentManager:
    return ExperimentManager()

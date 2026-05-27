"""Scheduled optimization loops and audit trail."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

from app.agents.governance.learning_governance import get_learning_governance
from app.agents.optimization.outcome_reinforcement import get_outcome_reinforcement
from app.agents.optimization.strategy_engine import get_strategy_engine
from app.agents.shared.evaluation.calibration import get_real_world_evaluator
from app.agents.shared.memory.intelligence import get_memory_intelligence
from app.agents.models.routing_intelligence import get_routing_intelligence


@dataclass
class OptimizationAudit:
    id: UUID
    job_name: str
    status: str
    actions: list[dict[str, Any]]
    metrics_before: dict[str, Any]
    metrics_after: dict[str, Any]
    rollback_snapshot: dict[str, Any] | None = None
    safety_score: float | None = None
    recorded_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "job_name": self.job_name,
            "status": self.status,
            "actions": self.actions,
            "metrics_before": self.metrics_before,
            "metrics_after": self.metrics_after,
            "rollback_snapshot": self.rollback_snapshot,
            "safety_score": self.safety_score,
            "recorded_at": self.recorded_at.isoformat(),
        }


class ContinuousOptimizationWorker:
    def __init__(self) -> None:
        self._audits: list[OptimizationAudit] = []
        self._last_snapshots: dict[str, dict[str, Any]] = {}

    def run_cycle(self, job_name: str = "full_cycle") -> dict[str, Any]:
        gov = get_learning_governance()
        before = self._metrics_snapshot()
        actions: list[dict[str, Any]] = []

        if not gov.guardrails_allow_optimization():
            audit = OptimizationAudit(
                id=uuid4(),
                job_name=job_name,
                status="blocked",
                actions=[{"action": "blocked", "reason": "learning_governance"}],
                metrics_before=before,
                metrics_after=before,
                safety_score=gov.safety_score(),
            )
            self._audits.append(audit)
            return audit.to_dict()

        delayed = get_outcome_reinforcement().process_delayed_rewards()
        actions.append({"action": "process_delayed_rewards", **delayed})

        from app.agents.feedback.ingestion import get_feedback_ingestion

        retries = get_feedback_ingestion().process_pending_retries()
        actions.append({"action": "ingestion_retries", **retries})

        opt = get_strategy_engine().optimize(auto_evolve=gov.allow_strategy_evolution())
        actions.append({"action": "strategy_optimize", "summary": {"actions": opt.get("actions", [])}})

        routing = get_routing_intelligence().effectiveness_report()
        actions.append({"action": "routing_snapshot", "tasks": len(routing) if isinstance(routing, dict) else 0})

        mem = get_memory_intelligence().snapshot()
        trust = mem.get("avg_trust")
        if trust is not None and trust < 0.4:
            actions.append({"action": "memory_trust_warning", "avg_trust": trust})

        after = self._metrics_snapshot()
        safety = gov.evaluate_optimization_delta(before, after)
        audit = OptimizationAudit(
            id=uuid4(),
            job_name=job_name,
            status="completed",
            actions=actions,
            metrics_before=before,
            metrics_after=after,
            rollback_snapshot=self._last_snapshots.get(job_name),
            safety_score=safety,
        )
        self._last_snapshots[job_name] = after
        self._audits.append(audit)
        if len(self._audits) > 200:
            self._audits = self._audits[-200:]
        return audit.to_dict()

    def rollback(self, job_name: str) -> dict[str, Any]:
        snap = self._last_snapshots.get(job_name)
        if not snap:
            return {"success": False, "reason": "no_snapshot"}
        audit = OptimizationAudit(
            id=uuid4(),
            job_name=f"rollback:{job_name}",
            status="rolled_back",
            actions=[{"action": "restore_snapshot"}],
            metrics_before=self._metrics_snapshot(),
            metrics_after=snap,
            rollback_snapshot=snap,
        )
        self._audits.append(audit)
        return {"success": True, "restored": snap}

    def list_audits(self, limit: int = 50) -> list[dict[str, Any]]:
        return [a.to_dict() for a in self._audits[-limit:]]

    @staticmethod
    def _metrics_snapshot() -> dict[str, Any]:
        from app.agents.optimization.reinforcement import get_reinforcement_engine

        return {
            "reinforcement": get_reinforcement_engine().recent_trends(),
            "evaluator": get_real_world_evaluator().accuracy_report(),
            "strategies": get_strategy_engine().rankings_snapshot()[:5],
        }


@lru_cache
def get_continuous_optimization() -> ContinuousOptimizationWorker:
    return ContinuousOptimizationWorker()

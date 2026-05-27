"""Central hook for post-run intelligence updates."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

from app.agents.knowledge.graph import get_knowledge_graph
from app.agents.optimization.experiments import get_experiment_manager
from app.agents.optimization.orchestration_tuning import get_orchestration_tuning
from app.agents.optimization.planning_optimizer import get_planning_optimizer
from app.agents.optimization.reinforcement import get_reinforcement_engine
from app.agents.optimization.strategy_engine import get_strategy_engine
from app.agents.tools import get_tool_registry


@dataclass
class OptimizationSnapshot:
    id: UUID
    workflow_run_id: UUID
    strategy_id: UUID | None
    planning_weights: dict[str, float]
    effectiveness_delta: float | None
    recorded_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "workflow_run_id": str(self.workflow_run_id),
            "strategy_id": str(self.strategy_id) if self.strategy_id else None,
            "planning_weights": self.planning_weights,
            "effectiveness_delta": self.effectiveness_delta,
            "recorded_at": self.recorded_at.isoformat(),
        }


class IntelligenceHub:
    def __init__(self) -> None:
        self._snapshots: list[OptimizationSnapshot] = []

    def prepare_submit_context(self, context: dict[str, Any]) -> dict[str, Any]:
        ctx = dict(context)
        exp = get_experiment_manager().assign_for_context(ctx)
        if exp:
            ctx["_experiment_assignment"] = exp
        return ctx

    def record_run_outcome(self, run: Any) -> dict[str, Any]:
        reinforcement = get_reinforcement_engine()
        strategies = get_strategy_engine()
        breakdown = reinforcement.score_run_for_reinforcement(run)

        strategy_id: UUID | None = None
        try:
            sid = run.context.get("execution_strategy_id")
            if sid:
                strategy_id = UUID(str(sid))
        except (ValueError, TypeError):
            strategy_id = None

        tool_metrics = get_tool_registry().get_metrics()
        rates = []
        for stats in tool_metrics.values():
            calls = stats.get("calls") or 0
            if calls:
                rates.append(stats.get("success", 0) / calls)
        tool_rate = sum(rates) / len(rates) if rates else None

        evt = reinforcement.record_from_run(
            run, strategy_id=strategy_id, breakdown=breakdown, tool_success_rate=tool_rate
        )

        updated_strategy = None
        if strategy_id:
            net = evt.reward - evt.penalty
            strategies.record_outcome(strategy_id, breakdown, reinforce_delta=net)
            strat = strategies.get(strategy_id)
            if strat:
                strat.effectiveness_score = reinforcement.strategy_reinforcement_update(
                    strat.effectiveness_score, strat.sample_size, evt
                )
                updated_strategy = strat.to_dict()

        exp_meta = run.context.get("_experiment_assignment") or {}
        if exp_meta.get("experiment_id"):
            try:
                get_experiment_manager().record_outcome(
                    UUID(str(exp_meta["experiment_id"])),
                    str(exp_meta.get("arm", "baseline")),
                    breakdown,
                )
            except (ValueError, TypeError):
                pass

        from app.agents.models.routing_intelligence import get_routing_intelligence

        get_routing_intelligence().ingest_from_run(run)

        from app.agents.shared.memory.intelligence import get_memory_intelligence

        get_memory_intelligence().record_retrieval_outcome(run, breakdown.memory_usefulness)

        outcome = run.state.value if hasattr(run.state, "value") else str(run.state)
        get_knowledge_graph().record_workflow_outcome(
            workflow_id=run.id,
            strategy_id=strategy_id,
            outcome=outcome,
            score=breakdown.composite,
            creator_id=run.creator_id,
            tool_names=list(tool_metrics.keys())[:20],
        )

        tuning = get_orchestration_tuning().snapshot(run.context)
        snap = OptimizationSnapshot(
            id=uuid4(),
            workflow_run_id=run.id,
            strategy_id=strategy_id,
            planning_weights=tuning.get("applied_weights") or {},
            effectiveness_delta=breakdown.composite,
        )
        self._snapshots.append(snap)
        if len(self._snapshots) > 500:
            self._snapshots = self._snapshots[-500:]

        from app.agents.optimization.outcome_reinforcement import get_outcome_reinforcement

        get_outcome_reinforcement().reinforce_from_execution(run, breakdown, strategy_id)

        if run.creator_id and run.final_output:
            from app.agents.creator_intelligence.profiles import get_creator_intelligence

            get_creator_intelligence().record_workflow_preferences(run.creator_id, run.final_output)

        result = {
            "execution_score": breakdown.to_dict(),
            "reinforcement_event": evt.to_dict(),
            "strategy": updated_strategy,
            "optimization_snapshot": snap.to_dict(),
        }
        return result

    def analytics_snapshot(self) -> dict[str, Any]:
        from app.agents.analytics.intelligence import get_intelligence_analytics

        return get_intelligence_analytics().full_dashboard()

    def recent_optimizations(self, limit: int = 50) -> list[dict[str, Any]]:
        return [s.to_dict() for s in self._snapshots[-limit:]]


@lru_cache
def get_intelligence_hub() -> IntelligenceHub:
    return IntelligenceHub()

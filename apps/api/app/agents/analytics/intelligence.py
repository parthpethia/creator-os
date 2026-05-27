"""Intelligence analytics aggregation for dashboards."""
from __future__ import annotations

from functools import lru_cache
from typing import Any

from app.agents.governance.performance_governance import get_performance_governance
from app.agents.knowledge.graph import get_knowledge_graph
from app.agents.learning.outcomes import get_outcome_learning
from app.agents.models.routing_intelligence import get_routing_intelligence
from app.agents.optimization.experiments import get_experiment_manager
from app.agents.optimization.intelligence_hub import get_intelligence_hub
from app.agents.optimization.planning_optimizer import get_planning_optimizer
from app.agents.optimization.reinforcement import get_reinforcement_engine
from app.agents.optimization.strategy_engine import get_strategy_engine
from app.agents.shared.memory.intelligence import get_memory_intelligence


class IntelligenceAnalytics:
    def full_dashboard(self) -> dict[str, Any]:
        learning = get_outcome_learning()
        return {
            "strategy_evolution": {
                "rankings": get_strategy_engine().rankings_snapshot(),
                "strategies": get_strategy_engine().list_strategies(),
            },
            "reinforcement_trends": get_reinforcement_engine().recent_trends(),
            "reinforcement_events": get_reinforcement_engine().list_events(limit=30),
            "experiments": get_experiment_manager().list_experiments(limit=20),
            "model_effectiveness": get_routing_intelligence().effectiveness_report(),
            "memory_intelligence": get_memory_intelligence().snapshot(),
            "orchestration_optimization": get_planning_optimizer().effectiveness_report(),
            "workflow_quality": learning.workflow_effectiveness(),
            "adaptation_history": get_intelligence_hub().recent_optimizations(limit=25),
            "knowledge_graph": get_knowledge_graph().subgraph(limit=50),
            "governance": get_performance_governance().safety_snapshot(),
            "reinforcement_heatmap": self._reinforcement_heatmap(),
            "external_learning": self._external_learning_snapshot(),
        }

    def _external_learning_snapshot(self) -> dict[str, Any]:
        from app.agents.analytics.business_intelligence import get_business_intelligence

        bi = get_business_intelligence().dashboard()
        return {
            "prediction_accuracy": bi.get("prediction_accuracy"),
            "retention_improvement": bi.get("retention_improvement"),
            "external_reinforcement_count": len(bi.get("external_reinforcement") or []),
        }

    def _reinforcement_heatmap(self) -> list[dict[str, Any]]:
        events = get_reinforcement_engine().list_events(limit=80)
        buckets: dict[str, list[float]] = {}
        for e in events:
            sid = e.get("strategy_id") or "unknown"
            buckets.setdefault(sid, []).append(float(e.get("reward", 0)) - float(e.get("penalty", 0)))
        heatmap = []
        for sid, vals in buckets.items():
            heatmap.append(
                {
                    "strategy_id": sid,
                    "avg_net": sum(vals) / len(vals),
                    "samples": len(vals),
                }
            )
        heatmap.sort(key=lambda x: -x["avg_net"])
        return heatmap


@lru_cache
def get_intelligence_analytics() -> IntelligenceAnalytics:
    return IntelligenceAnalytics()

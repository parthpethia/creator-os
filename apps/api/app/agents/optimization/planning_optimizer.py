"""Planning effectiveness and DAG optimization hints."""
from __future__ import annotations

from functools import lru_cache
from typing import Any

from app.agents.learning.outcomes import get_outcome_learning
from app.agents.orchestration.task_graph import TaskGraph


class PlanningOptimizer:
    """Learns from outcomes to suggest workflow structure improvements."""

    def __init__(self) -> None:
        self._structure_scores: list[dict[str, Any]] = []

    def score_structure(self, graph: TaskGraph, outcome_score: float) -> dict[str, Any]:
        agents = [n.agent_type for n in graph.nodes.values()]
        entry = {
            "agent_order": agents,
            "task_count": len(graph.nodes),
            "outcome_score": outcome_score,
        }
        self._structure_scores.append(entry)
        if len(self._structure_scores) > 200:
            self._structure_scores = self._structure_scores[-200:]
        return entry

    def best_structures(self, limit: int = 5) -> list[dict[str, Any]]:
        if not self._structure_scores:
            return []
        by_key: dict[str, list[float]] = {}
        meta: dict[str, dict[str, Any]] = {}
        for s in self._structure_scores:
            key = "->".join(s["agent_order"])
            by_key.setdefault(key, []).append(s["outcome_score"])
            meta[key] = s
        ranked = []
        for key, scores in by_key.items():
            ranked.append(
                {
                    "structure": key,
                    "avg_score": sum(scores) / len(scores),
                    "samples": len(scores),
                    "task_count": meta[key]["task_count"],
                }
            )
        ranked.sort(key=lambda x: (-x["avg_score"], -x["samples"]))
        return ranked[:limit]

    def optimize_dag_hints(self, goal: str, creator_id: UUID | None = None) -> dict[str, Any]:
        eff = get_outcome_learning().workflow_effectiveness()
        hints: dict[str, Any] = {"goal_prefix": goal[:60], "review_depth": "standard"}
        if (eff.get("avg_revisions") or 0) > 2:
            hints["review_depth"] = "deep"
            hints["insert_extra_review"] = True
        if (eff.get("success_rate") or 0) > 0.8:
            hints["review_depth"] = "light"
        if creator_id:
            from app.agents.creator_intelligence.profiles import get_creator_intelligence

            profile = get_creator_intelligence().get(creator_id)
            if profile:
                hints.update(profile.strategy_adaptation)
            from app.agents.audience.intelligence import get_audience_intelligence

            aud = get_audience_intelligence().get(creator_id)
            if aud and aud.adaptation_score < 0.45:
                hints["audience_alignment_boost"] = True
        best = self.best_structures(1)
        if best:
            hints["preferred_agent_order"] = best[0]["structure"].split("->")
        return hints

    def effectiveness_report(self) -> dict[str, Any]:
        return {
            "structures_tracked": len(self._structure_scores),
            "best_structures": self.best_structures(),
            "workflow_effectiveness": get_outcome_learning().workflow_effectiveness(),
        }


@lru_cache
def get_planning_optimizer() -> PlanningOptimizer:
    return PlanningOptimizer()

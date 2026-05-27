"""Workflow optimization policies derived from historical performance."""
from __future__ import annotations

from typing import Any

from app.agents.learning.outcomes import get_outcome_learning
from app.agents.optimization.execution_strategy import ExecutionStrategy


class WorkflowOptimizationPolicy:
    """Recommends strategy mutations based on measurable signals."""

    def __init__(self) -> None:
        self._learning = get_outcome_learning()

    def recommend(self, strategy: ExecutionStrategy) -> list[dict[str, Any]]:
        eff = self._learning.workflow_effectiveness()
        recs: list[dict[str, Any]] = []
        if eff.get("sample_size", 0) < 3:
            return recs

        if (eff.get("success_rate") or 0) < 0.55:
            recs.append(
                {
                    "action": "increase_review_aggressiveness",
                    "delta": 0.08,
                    "reason": "success_rate_below_target",
                }
            )
        if (eff.get("avg_revisions") or 0) > 2.5:
            recs.append(
                {
                    "action": "switch_model_policy",
                    "value": "quality_first",
                    "reason": "high_revision_count",
                }
            )
        if (eff.get("avg_cost_usd") or 0) > strategy.budget_profile.max_cost_usd * 0.85:
            recs.append(
                {
                    "action": "enable_cheap_first",
                    "reason": "cost_pressure",
                }
            )
        return recs

    def apply_recommendations(self, strategy: ExecutionStrategy) -> ExecutionStrategy:
        updated = ExecutionStrategy.from_dict(strategy.to_dict())
        for rec in self.recommend(strategy):
            action = rec.get("action")
            if action == "increase_review_aggressiveness":
                updated.review_aggressiveness = min(
                    0.95, updated.review_aggressiveness + float(rec.get("delta", 0.05))
                )
            elif action == "switch_model_policy":
                updated.model_policy = str(rec.get("value", "quality_first"))
            elif action == "enable_cheap_first":
                updated.model_policy = "cheap_first"
                updated.budget_profile.cheap_first = True
        return updated

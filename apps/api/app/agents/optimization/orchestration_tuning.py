"""Adaptive planning weights and orchestration tuning."""
from __future__ import annotations

from functools import lru_cache
from typing import Any

DEFAULT_PLANNING_WEIGHTS = {
    "strategist_priority": 1.0,
    "trend_priority": 0.9,
    "script_priority": 0.85,
    "review_depth": 1.0,
    "memory_update": 0.7,
    "parallel_tools": 1.0,
}


class OrchestrationTuningService:
    def merge_weights(self, context: dict[str, Any]) -> dict[str, float]:
        weights = dict(DEFAULT_PLANNING_WEIGHTS)
        overrides = context.get("planning_weights") or {}
        for k, v in overrides.items():
            try:
                weights[k] = float(v)
            except (TypeError, ValueError):
                continue
        return weights

    def tune_from_effectiveness(self, effectiveness: dict[str, Any]) -> dict[str, float]:
        weights = dict(DEFAULT_PLANNING_WEIGHTS)
        if effectiveness.get("sample_size", 0) < 5:
            return weights
        if (effectiveness.get("avg_revisions") or 0) > 2:
            weights["review_depth"] = 1.15
            weights["script_priority"] = 0.95
        if (effectiveness.get("success_rate") or 0) < 0.6:
            weights["strategist_priority"] = 1.1
        return weights

    def snapshot(self, context: dict[str, Any]) -> dict[str, Any]:
        from app.agents.learning.outcomes import get_outcome_learning

        eff = get_outcome_learning().workflow_effectiveness()
        return {
            "applied_weights": self.merge_weights(context),
            "suggested_weights": self.tune_from_effectiveness(eff),
            "effectiveness": eff,
        }


@lru_cache
def get_orchestration_tuning() -> OrchestrationTuningService:
    return OrchestrationTuningService()

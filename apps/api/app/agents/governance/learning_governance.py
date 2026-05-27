"""Long-term learning governance and anti-exploitation guardrails."""
from __future__ import annotations

from functools import lru_cache
from typing import Any

from app.agents.optimization.reinforcement import get_reinforcement_engine
from app.agents.shared.evaluation.calibration import get_real_world_evaluator


class LearningGovernanceService:
    def __init__(self) -> None:
        self._engagement_hack_threshold = 0.92
        self._quality_floor = 0.35
        self._optimization_paused = False

    def guardrails_allow_optimization(self) -> bool:
        return not self._optimization_paused

    def allow_strategy_evolution(self) -> bool:
        trends = get_reinforcement_engine().recent_trends()
        if trends.get("sample_size", 0) < 3:
            return True
        if trends.get("avg_penalty", 0) > 0.35:
            return False
        return True

    def safety_score(self) -> float:
        eval_report = get_real_world_evaluator().accuracy_report()
        mae = eval_report.get("mean_absolute_error")
        drift = eval_report.get("drift_rate", 0)
        base = 0.75
        if mae is not None:
            base -= min(0.3, mae * 0.5)
        base -= min(0.2, drift * 0.3)
        return max(0.0, min(1.0, base))

    def mutation_safety_score(self, avg_net: float, stability: float) -> float:
        if avg_net < 0.2:
            return 0.3
        return max(0.0, min(1.0, 0.4 + avg_net * 0.35 + stability * 0.25))

    def evaluate_optimization_delta(self, before: dict[str, Any], after: dict[str, Any]) -> float:
        b_reward = (before.get("reinforcement") or {}).get("avg_reward", 0.5)
        a_reward = (after.get("reinforcement") or {}).get("avg_reward", 0.5)
        b_mae = (before.get("evaluator") or {}).get("mean_absolute_error")
        a_mae = (after.get("evaluator") or {}).get("mean_absolute_error")
        score = 0.7
        if a_reward < b_reward - 0.1:
            score -= 0.2
        if b_mae is not None and a_mae is not None and a_mae > b_mae + 0.05:
            score -= 0.15
        if self._detect_engagement_hacking(after):
            score -= 0.25
            self._optimization_paused = True
        return max(0.0, min(1.0, score))

    def reinforcement_safety_score(self, reward: float, quality: float, engagement: float) -> float:
        if engagement > self._engagement_hack_threshold and quality < self._quality_floor:
            return 0.2
        if reward > 0.95 and quality < 0.4:
            return 0.25
        return 0.85

    def learning_rules_snapshot(self) -> dict[str, Any]:
        return {
            "optimization_paused": self._optimization_paused,
            "engagement_hack_threshold": self._engagement_hack_threshold,
            "quality_floor": self._quality_floor,
            "safety_score": self.safety_score(),
        }

    def resume_optimization(self) -> None:
        self._optimization_paused = False

    @staticmethod
    def _detect_engagement_hacking(metrics: dict[str, Any]) -> bool:
        eval_report = metrics.get("evaluator") or {}
        bias = eval_report.get("bias_flags") or {}
        over = bias.get("over_predict", 0)
        under = bias.get("under_predict", 0)
        return over > under * 3 and over > 15


@lru_cache
def get_learning_governance() -> LearningGovernanceService:
    return LearningGovernanceService()

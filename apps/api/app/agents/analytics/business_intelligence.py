"""Business intelligence dashboards for external learning."""
from __future__ import annotations

from functools import lru_cache
from typing import Any

from app.agents.audience.intelligence import get_audience_intelligence
from app.agents.creator_intelligence.profiles import get_creator_intelligence
from app.agents.feedback.store import get_feedback_store
from app.agents.governance.learning_governance import get_learning_governance
from app.agents.optimization.continuous import get_continuous_optimization
from app.agents.optimization.outcome_reinforcement import get_outcome_reinforcement
from app.agents.optimization.reinforcement import get_reinforcement_engine
from app.agents.optimization.strategy_engine import get_strategy_engine
from app.agents.optimization.strategy_evolution import get_strategy_evolution
from app.agents.shared.evaluation.calibration import get_real_world_evaluator


class BusinessIntelligenceLayer:
    def dashboard(self) -> dict[str, Any]:
        reinforcement = get_reinforcement_engine()
        external = get_outcome_reinforcement()
        return {
            "creator_growth": self._creator_growth(),
            "workflow_roi": self._workflow_roi(),
            "audience_engagement": self._audience_engagement(),
            "strategy_effectiveness": get_strategy_engine().rankings_snapshot(),
            "model_efficiency": reinforcement.recent_trends(),
            "retention_improvement": self._retention_improvement(),
            "cost_vs_outcome": self._cost_outcome(),
            "reinforcement_trends": reinforcement.recent_trends(),
            "external_reinforcement": external.list_updates(limit=20),
            "prediction_accuracy": get_real_world_evaluator().accuracy_report(),
            "strategy_generations": get_strategy_evolution().list_generations(limit=15),
            "optimization_audits": get_continuous_optimization().list_audits(limit=10),
            "learning_governance": get_learning_governance().learning_rules_snapshot(),
        }

    def _creator_growth(self) -> dict[str, Any]:
        intel = get_creator_intelligence()
        profiles = [p.to_dict() for p in intel._profiles.values()]  # noqa: SLF001
        if not profiles:
            return {"profiles_tracked": 0}
        avg_platform = {}
        for p in profiles:
            for plat, score in (p.get("platform_strengths") or {}).items():
                avg_platform[plat] = avg_platform.get(plat, 0.0) + score
        n = len(profiles)
        return {
            "profiles_tracked": n,
            "avg_platform_strength": {k: round(v / n, 4) for k, v in avg_platform.items()},
        }

    @staticmethod
    def _workflow_roi() -> dict[str, Any]:
        from app.agents.learning.outcomes import get_outcome_learning

        eff = get_outcome_learning().workflow_effectiveness()
        trends = get_reinforcement_engine().recent_trends()
        avg_cost = eff.get("avg_cost_usd") or 0
        avg_net = trends.get("avg_net") or 0
        roi = (avg_net / avg_cost) if avg_cost else None
        return {"workflow_effectiveness": eff, "estimated_roi": roi}

    @staticmethod
    def _audience_engagement() -> dict[str, Any]:
        svc = get_audience_intelligence()
        scores = [p.adaptation_score for p in svc._profiles.values()]  # noqa: SLF001
        return {
            "audiences_tracked": len(scores),
            "avg_adaptation_score": sum(scores) / len(scores) if scores else None,
        }

    @staticmethod
    def _retention_improvement() -> dict[str, Any]:
        snaps = get_feedback_store().list_snapshots(limit=100)
        with_curve = [s for s in snaps if s.get("engagement_score")]
        if len(with_curve) < 2:
            return {"sample_size": len(with_curve)}
        first_half = with_curve[: len(with_curve) // 2]
        second_half = with_curve[len(with_curve) // 2 :]
        avg = lambda xs: sum(x["engagement_score"] for x in xs) / len(xs)
        return {
            "sample_size": len(with_curve),
            "early_avg_engagement": round(avg(first_half), 4),
            "recent_avg_engagement": round(avg(second_half), 4),
            "delta": round(avg(second_half) - avg(first_half), 4),
        }

    @staticmethod
    def _cost_outcome() -> dict[str, Any]:
        from app.agents.learning.outcomes import get_outcome_learning

        eff = get_outcome_learning().workflow_effectiveness()
        ext = get_outcome_reinforcement().list_updates(limit=50)
        if not ext:
            return {"avg_cost_usd": eff.get("avg_cost_usd"), "avg_outcome_reward": None}
        rewards = [u["reward"] - u["penalty"] for u in ext]
        return {
            "avg_cost_usd": eff.get("avg_cost_usd"),
            "avg_outcome_reward": sum(rewards) / len(rewards),
        }


@lru_cache
def get_business_intelligence() -> BusinessIntelligenceLayer:
    return BusinessIntelligenceLayer()

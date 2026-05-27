"""Strategy selection, ranking, comparison, and evolution."""
from __future__ import annotations

import hashlib
import random
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

from app.agents.optimization.execution_strategy import (
    ExecutionStrategy,
    StrategyStatus,
    default_strategies,
)
from app.agents.optimization.policies import WorkflowOptimizationPolicy
from app.agents.optimization.scoring import ExecutionScoreBreakdown, compare_strategy_scores


class StrategyEngine:
    """In-process strategy registry (mirrors migration 00017 for production)."""

    def __init__(self) -> None:
        self._strategies: dict[UUID, ExecutionStrategy] = {}
        self._by_slug: dict[str, UUID] = {}
        self._rankings: list[dict[str, Any]] = []
        self._policy = WorkflowOptimizationPolicy()
        for s in default_strategies():
            self.register(s)

    def register(self, strategy: ExecutionStrategy) -> ExecutionStrategy:
        self._strategies[strategy.id] = strategy
        self._by_slug[strategy.slug] = strategy.id
        return strategy

    def get(self, strategy_id: UUID) -> ExecutionStrategy | None:
        return self._strategies.get(strategy_id)

    def get_by_slug(self, slug: str) -> ExecutionStrategy | None:
        sid = self._by_slug.get(slug)
        return self._strategies.get(sid) if sid else None

    def list_strategies(self, include_archived: bool = False) -> list[dict[str, Any]]:
        items = []
        for s in self._strategies.values():
            if not include_archived and s.status == StrategyStatus.ARCHIVED:
                continue
            items.append(s.to_dict())
        return sorted(items, key=lambda x: (-x["effectiveness_score"], x["name"]))

    def select_for_context(self, context: dict[str, Any]) -> ExecutionStrategy:
        if context.get("execution_strategy_id"):
            try:
                chosen = self.get(UUID(str(context["execution_strategy_id"])))
                if chosen and chosen.status != StrategyStatus.QUARANTINED:
                    return chosen
            except (ValueError, TypeError):
                pass

        if context.get("execution_strategy_slug"):
            chosen = self.get_by_slug(str(context["execution_strategy_slug"]))
            if chosen and chosen.status != StrategyStatus.QUARANTINED:
                return chosen

        experiment = context.get("_experiment_assignment")
        if experiment and experiment.get("strategy_id"):
            try:
                chosen = self.get(UUID(str(experiment["strategy_id"])))
                if chosen:
                    return chosen
            except (ValueError, TypeError):
                pass

        active = [
            s
            for s in self._strategies.values()
            if s.status in (StrategyStatus.ACTIVE, StrategyStatus.EXPERIMENTAL)
        ]
        if not active:
            return default_strategies()[0]

        creator_key = str(context.get("creator_id") or "global")
        bucket = int(hashlib.sha256(creator_key.encode()).hexdigest()[:8], 16) % 100
        ranked = self.rank_strategies()
        if ranked and bucket < 15 and len(ranked) > 1:
            slug = ranked[1]["slug"]
            alt = self.get_by_slug(slug)
            if alt:
                return alt

        return ranked[0]["_strategy"] if ranked else active[0]

    def rank_strategies(self) -> list[dict[str, Any]]:
        active = [
            s
            for s in self._strategies.values()
            if s.status != StrategyStatus.ARCHIVED
        ]
        active.sort(key=lambda s: (-s.effectiveness_score, -s.sample_size, s.name))
        ranked: list[dict[str, Any]] = []
        for i, s in enumerate(active):
            ranked.append(
                {
                    "rank": i + 1,
                    "strategy_id": str(s.id),
                    "slug": s.slug,
                    "name": s.name,
                    "status": s.status.value,
                    "effectiveness_score": round(s.effectiveness_score, 4),
                    "sample_size": s.sample_size,
                    "_strategy": s,
                }
            )
        self._rankings = [{k: v for k, v in r.items() if k != "_strategy"} for r in ranked]
        return ranked

    def compare(
        self,
        strategy_a_id: UUID,
        strategy_b_id: UUID,
        score_a: ExecutionScoreBreakdown,
        score_b: ExecutionScoreBreakdown,
    ) -> dict[str, Any]:
        sa = self.get(strategy_a_id)
        sb = self.get(strategy_b_id)
        return {
            "strategy_a": sa.to_dict() if sa else None,
            "strategy_b": sb.to_dict() if sb else None,
            "comparison": compare_strategy_scores(score_a, score_b),
        }

    def record_outcome(
        self,
        strategy_id: UUID,
        breakdown: ExecutionScoreBreakdown,
        *,
        reinforce_delta: float | None = None,
    ) -> ExecutionStrategy | None:
        strategy = self.get(strategy_id)
        if not strategy:
            return None
        strategy.sample_size += 1
        delta = reinforce_delta if reinforce_delta is not None else breakdown.composite
        weight = 0.12 if strategy.sample_size < 10 else 0.06
        strategy.effectiveness_score = strategy.effectiveness_score * (1 - weight) + delta * weight
        strategy.updated_at = datetime.now(timezone.utc)
        if strategy.sample_size >= 8 and strategy.effectiveness_score < 0.35:
            strategy.status = StrategyStatus.QUARANTINED
        elif strategy.effectiveness_score > 0.72 and strategy.status == StrategyStatus.EXPERIMENTAL:
            strategy.status = StrategyStatus.ACTIVE
        self.rank_strategies()
        return strategy

    def evolve_strategy(self, strategy_id: UUID) -> ExecutionStrategy | None:
        base = self.get(strategy_id)
        if not base:
            return None
        mutated = self._policy.apply_recommendations(base)
        mutated.id = uuid4()
        mutated.parent_strategy_id = base.id
        mutated.version = base.version + 1
        mutated.slug = f"{base.slug}_v{mutated.version}"
        mutated.name = f"{base.name} (evolved)"
        mutated.status = StrategyStatus.EXPERIMENTAL
        mutated.sample_size = 0
        mutated.effectiveness_score = base.effectiveness_score * 0.95
        mutated.lineage = {
            "parent_slug": base.slug,
            "parent_version": base.version,
            "evolved_at": datetime.now(timezone.utc).isoformat(),
        }
        return self.register(mutated)

    def generate_challenger(self, baseline_id: UUID) -> ExecutionStrategy | None:
        baseline = self.get(baseline_id)
        if not baseline:
            return None
        challenger = ExecutionStrategy.from_dict(baseline.to_dict())
        challenger.id = uuid4()
        challenger.parent_strategy_id = baseline.id
        challenger.version = baseline.version + 1
        challenger.slug = f"{baseline.slug}_challenger_{challenger.id.hex[:6]}"
        challenger.name = f"{baseline.name} challenger"
        challenger.status = StrategyStatus.EXPERIMENTAL
        challenger.sample_size = 0
        policies = ["cheap_first", "quality_first", "balanced"]
        challenger.model_policy = random.choice([p for p in policies if p != baseline.model_policy])
        challenger.review_aggressiveness = max(
            0.2, min(0.9, baseline.review_aggressiveness + random.choice([-0.1, 0.1]))
        )
        challenger.effectiveness_score = baseline.effectiveness_score
        return self.register(challenger)

    def apply_to_submit(
        self,
        context: dict[str, Any],
        thresholds: Any,
        budget: Any,
    ) -> tuple[dict[str, Any], Any, Any, ExecutionStrategy]:
        strategy = self.select_for_context(context)
        ctx = dict(context)
        ctx["execution_strategy_id"] = str(strategy.id)
        ctx["execution_strategy_slug"] = strategy.slug
        ctx.setdefault("model_policy", strategy.model_policy)
        ctx["memory_weight"] = strategy.memory_weight
        ctx["tool_preferences"] = dict(strategy.tool_preferences)
        ctx["planning_weights"] = dict(strategy.planning_weights)

        if hasattr(thresholds, "approve_min"):
            thresholds.approve_min = strategy.apply_review_delta(thresholds.approve_min)
        if hasattr(budget, "max_revisions") and strategy.budget_profile.max_revisions:
            budget.max_revisions = min(budget.max_revisions, strategy.budget_profile.max_revisions)
        if hasattr(budget, "max_cost_usd"):
            budget.max_cost_usd = min(budget.max_cost_usd, strategy.budget_profile.max_cost_usd)
        if strategy.budget_profile.cheap_first:
            ctx["cheap_first"] = True
        return ctx, thresholds, budget, strategy

    def rankings_snapshot(self) -> list[dict[str, Any]]:
        if not self._rankings:
            self.rank_strategies()
        return list(self._rankings)

    def optimize(self, *, auto_evolve: bool = True) -> dict[str, Any]:
        ranked = self.rank_strategies()
        actions: list[dict[str, Any]] = []
        if ranked:
            top = ranked[0]
            bottom = ranked[-1]
            if bottom["effectiveness_score"] < 0.4 and bottom["sample_size"] >= 5:
                s = self.get(UUID(bottom["strategy_id"]))
                if s:
                    s.status = StrategyStatus.ARCHIVED
                    actions.append({"action": "archive", "strategy_id": bottom["strategy_id"]})
            if auto_evolve and top["sample_size"] >= 10:
                evolved = self.evolve_strategy(UUID(top["strategy_id"]))
                if evolved:
                    actions.append({"action": "evolve", "strategy_id": str(evolved.id)})
        recs = self._policy.recommend(
            self.get(UUID(ranked[0]["strategy_id"])) if ranked else default_strategies()[0]
        )
        return {
            "rankings": self.rankings_snapshot(),
            "actions": actions,
            "recommendations": recs,
        }


@lru_cache
def get_strategy_engine() -> StrategyEngine:
    return StrategyEngine()

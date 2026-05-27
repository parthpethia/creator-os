"""Sprint 10: Adaptive orchestration policies from historical outcomes."""
from __future__ import annotations

from functools import lru_cache
from typing import Any
from uuid import UUID

from app.agents.learning.outcomes import get_outcome_learning
from app.agents.governance.cost_governance import get_cost_governance
from app.agents.policy import ExecutionContext, PolicyEngine, PolicyOutcome, WorkflowBudget


class AdaptivePolicyService:
    def __init__(self, policy: PolicyEngine | None = None) -> None:
        from app.agents.policy import get_policy_engine

        self._policy = policy or get_policy_engine()
        self._learning = get_outcome_learning()
        self._cost = get_cost_governance()

    def apply_to_submit_context(self, context: dict[str, Any]) -> dict[str, Any]:
        ctx = dict(context)
        if ctx.get("use_adaptive_thresholds", True):
            adaptive = self._learning.adaptive_thresholds(
                base_approve_min=float(ctx.get("approve_min", 0.8))
            )
            ctx["_adaptive_thresholds"] = adaptive
        if ctx.get("cheap_first") or self._budget_pressure(ctx):
            ctx.setdefault("model_policy", "cheap_first")
        return ctx

    def thresholds_from_context(self, context: dict[str, Any], default_approve: float) -> float:
        adaptive = context.get("_adaptive_thresholds") or self._learning.adaptive_thresholds(default_approve)
        return float(adaptive.get("approve_min", default_approve))

    async def evaluate_with_adaptation(self, ctx: ExecutionContext) -> Any:
        decision = await self._policy.evaluate(ctx)
        if ctx.budget and ctx.budget.cost_used / max(ctx.budget.max_cost_usd, 0.01) > 0.85:
            if decision.outcome == PolicyOutcome.ALLOW and ctx.action == "agent_execute":
                if ctx.requested_model is None:
                    ctx.metadata = {**(ctx.metadata or {}), "downgrade": "cheap_first"}
        return decision

    def optimization_strategies(self) -> list[dict[str, str]]:
        eff = self._learning.workflow_effectiveness()
        strategies = []
        if eff.get("sample_size", 0) >= 5 and (eff.get("success_rate") or 0) < 0.6:
            strategies.append(
                {
                    "id": "tighten_review",
                    "description": "Increase approve_min when success rate drops",
                }
            )
        if eff.get("avg_revisions", 0) > 2:
            strategies.append(
                {
                    "id": "cheap_first_script",
                    "description": "Use cheap-first models for script drafts, escalate on revise",
                }
            )
        strategies.append(
            {
                "id": "reinforce_success_memory",
                "description": "Boost memory importance for APPROVED workflows",
            }
        )
        return strategies

    def _budget_pressure(self, context: dict[str, Any]) -> bool:
        tenant = context.get("tenant_id")
        if not tenant:
            return False
        try:
            status = self._cost.tenant_quota_status(UUID(str(tenant)))
            return status.get("pressure", 0) > 0.8
        except (ValueError, TypeError):
            return False


@lru_cache
def get_adaptive_policy() -> AdaptivePolicyService:
    return AdaptivePolicyService()

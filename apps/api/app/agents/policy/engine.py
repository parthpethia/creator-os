"""Sprint 9: Policy Engine implementation.

Every workflow / agent / tool action funnels through `PolicyEngine.evaluate`
which returns a `PolicyDecision`. Decisions are deterministic, structured, and
persisted via `policy_decisions` for auditability.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from functools import lru_cache
from typing import Any, Iterable
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class PolicyOutcome(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_APPROVAL = "require_approval"
    ESCALATE = "escalate"


class PolicyDecision(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    outcome: PolicyOutcome
    reason: str
    workflow_run_id: UUID | None = None
    agent_id: str | None = None
    action: str
    metadata: dict[str, Any] = {}
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class WorkflowBudget:
    max_tokens: int = 200_000
    max_tool_calls: int = 300
    max_revisions: int = 5
    max_workflow_duration_s: int = 900
    max_concurrent_tasks: int = 8
    max_cost_usd: float = 1.50

    tokens_used: int = 0
    tool_calls_used: int = 0
    revisions_used: int = 0
    cost_used: float = 0.0


@dataclass
class ExecutionContext:
    action: str  # e.g. "tool_call", "agent_execute", "workflow_start"
    workflow_run_id: UUID | None = None
    agent_id: str | None = None
    tenant_id: UUID | None = None
    creator_id: UUID | None = None
    tool_name: str | None = None
    requested_model: str | None = None
    estimated_tokens: int = 0
    estimated_cost: float = 0.0
    budget: WorkflowBudget | None = None
    requires_human_approval: bool = False
    is_escalated: bool = False
    user_permissions: set[str] = field(default_factory=set)
    metadata: dict[str, Any] = field(default_factory=dict)


class PolicyEngine:
    """Single point of policy evaluation for the autonomous runtime."""

    def __init__(self) -> None:
        self._restricted_tools: set[str] = set()
        self._restricted_models: set[str] = set()
        self._tenant_budgets: dict[UUID, WorkflowBudget] = {}
        self._decisions: list[PolicyDecision] = []
        self._max_history = 1000
        self._approval_required_actions: set[str] = {"publish_content"}
        self._escalation_threshold_failures = 3
        self._failure_counts: dict[str, int] = {}

    # -------- configuration helpers --------
    def restrict_tools(self, names: Iterable[str]) -> None:
        self._restricted_tools.update(names)

    def restrict_models(self, names: Iterable[str]) -> None:
        self._restricted_models.update(names)

    def set_tenant_budget(self, tenant_id: UUID, budget: WorkflowBudget) -> None:
        self._tenant_budgets[tenant_id] = budget

    def get_tenant_budget(self, tenant_id: UUID | None) -> WorkflowBudget | None:
        if tenant_id is None:
            return None
        return self._tenant_budgets.get(tenant_id)

    def register_failure(self, key: str) -> int:
        self._failure_counts[key] = self._failure_counts.get(key, 0) + 1
        return self._failure_counts[key]

    def reset_failures(self, key: str) -> None:
        self._failure_counts.pop(key, None)

    def get_history(self, limit: int = 100) -> list[PolicyDecision]:
        return self._decisions[-limit:]

    # -------- core evaluation --------
    async def evaluate(self, context: ExecutionContext) -> PolicyDecision:
        decision = self._decide(context)
        self._decisions.append(decision)
        if len(self._decisions) > self._max_history:
            self._decisions = self._decisions[-self._max_history:]

        logger.info(
            "policy_decision action=%s outcome=%s agent=%s wf=%s reason=%s",
            context.action,
            decision.outcome.value,
            context.agent_id,
            context.workflow_run_id,
            decision.reason,
        )
        return decision

    def _decide(self, ctx: ExecutionContext) -> PolicyDecision:
        if ctx.action in self._approval_required_actions and not ctx.requires_human_approval:
            return PolicyDecision(
                outcome=PolicyOutcome.REQUIRE_APPROVAL,
                reason=f"Action '{ctx.action}' requires explicit human approval",
                workflow_run_id=ctx.workflow_run_id,
                agent_id=ctx.agent_id,
                action=ctx.action,
            )

        if ctx.tool_name and ctx.tool_name in self._restricted_tools:
            return PolicyDecision(
                outcome=PolicyOutcome.DENY,
                reason=f"Tool '{ctx.tool_name}' is restricted by policy",
                workflow_run_id=ctx.workflow_run_id,
                agent_id=ctx.agent_id,
                action=ctx.action,
            )

        if ctx.requested_model and ctx.requested_model in self._restricted_models:
            return PolicyDecision(
                outcome=PolicyOutcome.DENY,
                reason=f"Model '{ctx.requested_model}' is restricted by policy",
                workflow_run_id=ctx.workflow_run_id,
                agent_id=ctx.agent_id,
                action=ctx.action,
            )

        budget = ctx.budget or self.get_tenant_budget(ctx.tenant_id) or WorkflowBudget()

        if ctx.estimated_tokens and budget.tokens_used + ctx.estimated_tokens > budget.max_tokens:
            return PolicyDecision(
                outcome=PolicyOutcome.DENY,
                reason="Token budget exceeded",
                workflow_run_id=ctx.workflow_run_id,
                agent_id=ctx.agent_id,
                action=ctx.action,
                metadata={
                    "tokens_used": budget.tokens_used,
                    "requested": ctx.estimated_tokens,
                    "max_tokens": budget.max_tokens,
                },
            )

        if ctx.estimated_cost and budget.cost_used + ctx.estimated_cost > budget.max_cost_usd:
            return PolicyDecision(
                outcome=PolicyOutcome.DENY,
                reason="Cost budget exceeded",
                workflow_run_id=ctx.workflow_run_id,
                agent_id=ctx.agent_id,
                action=ctx.action,
                metadata={
                    "cost_used": budget.cost_used,
                    "requested": ctx.estimated_cost,
                    "max_cost": budget.max_cost_usd,
                },
            )

        if ctx.action == "tool_call" and budget.tool_calls_used >= budget.max_tool_calls:
            return PolicyDecision(
                outcome=PolicyOutcome.DENY,
                reason="Tool call budget exceeded",
                workflow_run_id=ctx.workflow_run_id,
                agent_id=ctx.agent_id,
                action=ctx.action,
            )

        if ctx.action == "revision" and budget.revisions_used >= budget.max_revisions:
            return PolicyDecision(
                outcome=PolicyOutcome.ESCALATE,
                reason="Max revisions reached; escalating to human review",
                workflow_run_id=ctx.workflow_run_id,
                agent_id=ctx.agent_id,
                action=ctx.action,
            )

        failure_key = f"{ctx.workflow_run_id}:{ctx.agent_id or ctx.action}"
        if self._failure_counts.get(failure_key, 0) >= self._escalation_threshold_failures:
            return PolicyDecision(
                outcome=PolicyOutcome.ESCALATE,
                reason="Failure threshold exceeded; escalating",
                workflow_run_id=ctx.workflow_run_id,
                agent_id=ctx.agent_id,
                action=ctx.action,
                metadata={"failures": self._failure_counts[failure_key]},
            )

        if ctx.is_escalated:
            return PolicyDecision(
                outcome=PolicyOutcome.REQUIRE_APPROVAL,
                reason="Execution flagged for human review",
                workflow_run_id=ctx.workflow_run_id,
                agent_id=ctx.agent_id,
                action=ctx.action,
            )

        return PolicyDecision(
            outcome=PolicyOutcome.ALLOW,
            reason="Within budget and permissions",
            workflow_run_id=ctx.workflow_run_id,
            agent_id=ctx.agent_id,
            action=ctx.action,
        )

    def charge(
        self,
        budget: WorkflowBudget,
        *,
        tokens: int = 0,
        tool_calls: int = 0,
        revisions: int = 0,
        cost: float = 0.0,
    ) -> None:
        budget.tokens_used += tokens
        budget.tool_calls_used += tool_calls
        budget.revisions_used += revisions
        budget.cost_used += cost


@lru_cache
def get_policy_engine() -> PolicyEngine:
    return PolicyEngine()

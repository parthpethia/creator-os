"""Sprint 9: Autonomous Creator Runtime.

End-to-end autonomous workflow:
  Goal Submission
  → Strategist decomposes objective
  → Trend Analyst gathers/scores opportunities
  → Memory retrieval injects creator context
  → Scriptwriter generates content
  → Reviewer critiques and scores
  → Revision loop improves outputs automatically
  → Final approved output returned
  → Memory updated with learnings
  → Full execution traces persisted

This module wraps the existing OrchestratorEngine without modifying its core.
It composes agents (which still implement the BaseAgent contract), ToolRegistry,
ModelRouter, PolicyEngine, MemoryInfluenceService, and the WorkflowBus to produce
real autonomous executions.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Awaitable, Callable
from uuid import UUID, uuid4

from app.agents.base.agent import AgentInput
from app.agents.base.state import WorkflowState
from app.agents.factory import get_agent_router
from app.agents.models import get_model_router
from app.agents.orchestration.messaging import MessageType, WorkflowBus
from app.agents.orchestration.review_loop import (
    ReviewDecision,
    ReviewThresholds,
    ReviewVerdict,
    synthesize_review_verdict,
)
from app.agents.policy import (
    ExecutionContext,
    PolicyEngine,
    PolicyOutcome,
    WorkflowBudget,
    get_policy_engine,
)
from app.agents.shared.memory.influence import (
    MemoryInfluence,
    MemoryInfluenceService,
    get_memory_influence_service,
)
from app.agents.tools import ToolExecutionContext, get_tool_registry

logger = logging.getLogger(__name__)


class AutonomousState(str, Enum):
    PENDING = "PENDING"
    PLANNING = "PLANNING"
    ANALYZING = "ANALYZING"
    GENERATING = "GENERATING"
    REVIEWING = "REVIEWING"
    REVISING = "REVISING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    FINALIZING = "FINALIZING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    ESCALATED = "ESCALATED"
    CANCELLED = "CANCELLED"


@dataclass
class WorkflowEvent:
    workflow_run_id: UUID
    event_type: str
    data: dict[str, Any] = field(default_factory=dict)
    agent_id: str | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "workflow_run_id": str(self.workflow_run_id),
            "event_type": self.event_type,
            "agent_id": self.agent_id,
            "data": self.data,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class AutonomousRun:
    """In-memory representation of an autonomous workflow execution."""

    id: UUID
    goal: str
    creator_id: UUID | None
    tenant_id: UUID | None
    context: dict[str, Any]
    state: AutonomousState = AutonomousState.PENDING
    budget: WorkflowBudget = field(default_factory=WorkflowBudget)
    thresholds: ReviewThresholds = field(default_factory=ReviewThresholds)
    started_at: datetime | None = None
    completed_at: datetime | None = None
    final_output: dict[str, Any] | None = None
    last_verdict: ReviewVerdict | None = None
    revision_count: int = 0
    paused_for_approval: bool = False
    approval_payload: dict[str, Any] | None = None
    approval_resume: Callable[[bool, dict[str, Any] | None], Awaitable[None]] | None = None
    events: list[WorkflowEvent] = field(default_factory=list)
    bus: WorkflowBus = field(init=False)
    cancelled: bool = False

    def __post_init__(self) -> None:
        self.bus = WorkflowBus(self.id)

    def snapshot(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "goal": self.goal,
            "creator_id": str(self.creator_id) if self.creator_id else None,
            "tenant_id": str(self.tenant_id) if self.tenant_id else None,
            "state": self.state.value,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "revision_count": self.revision_count,
            "budget": {
                "max_revisions": self.budget.max_revisions,
                "revisions_used": self.budget.revisions_used,
                "max_tool_calls": self.budget.max_tool_calls,
                "tool_calls_used": self.budget.tool_calls_used,
                "max_tokens": self.budget.max_tokens,
                "tokens_used": self.budget.tokens_used,
                "max_cost_usd": self.budget.max_cost_usd,
                "cost_used": round(self.budget.cost_used, 4),
            },
            "last_verdict": self.last_verdict.to_dict() if self.last_verdict else None,
            "paused_for_approval": self.paused_for_approval,
            "approval_payload": self.approval_payload,
            "final_output": self.final_output,
        }


class AutonomousCreatorRuntime:
    """Runtime that executes the full autonomous creator pipeline.

    Composition (no override of the base OrchestratorEngine):
      • AgentRouter → BaseAgent instances
      • ToolRegistry → structured tool execution
      • ModelRouter → provider/model selection
      • PolicyEngine → permission/budget gating
      • MemoryInfluenceService → contextual influence
      • WorkflowBus → inter-agent messaging
      • ReviewVerdict → ReviewDecision-driven revision loop
    """

    def __init__(
        self,
        *,
        policy: PolicyEngine | None = None,
        memory: MemoryInfluenceService | None = None,
        tool_registry=None,
        model_router=None,
    ) -> None:
        self._policy = policy or get_policy_engine()
        self._memory = memory or get_memory_influence_service()
        self._tools = tool_registry or get_tool_registry()
        self._models = model_router or get_model_router()
        self._agent_router = get_agent_router()
        self._runs: dict[UUID, AutonomousRun] = {}
        self._event_handlers: list[Callable[[WorkflowEvent], None]] = []

    # ------------------------ Public API ------------------------
    def on_event(self, handler: Callable[[WorkflowEvent], None]) -> None:
        self._event_handlers.append(handler)

    def get_run(self, workflow_id: UUID) -> AutonomousRun | None:
        return self._runs.get(workflow_id)

    def list_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        runs = sorted(
            self._runs.values(),
            key=lambda r: r.started_at or datetime.min.replace(tzinfo=timezone.utc),
            reverse=True,
        )
        return [r.snapshot() for r in runs[:limit]]

    async def submit(
        self,
        *,
        goal: str,
        creator_id: UUID | None = None,
        tenant_id: UUID | None = None,
        context: dict[str, Any] | None = None,
        budget: WorkflowBudget | None = None,
        thresholds: ReviewThresholds | None = None,
        workflow_template: str | None = None,
    ) -> UUID:
        ctx = dict(context or {})
        if workflow_template:
            ctx.setdefault("workflow_template", workflow_template)

        from app.agents.policy.adaptive_rules import get_adaptive_policy
        from app.agents.optimization.intelligence_hub import get_intelligence_hub
        from app.agents.optimization.strategy_engine import get_strategy_engine
        from app.agents.governance.performance_governance import get_performance_governance

        adaptive = get_adaptive_policy()
        ctx = adaptive.apply_to_submit_context(ctx)
        ctx = get_intelligence_hub().prepare_submit_context(ctx)
        budget = budget or WorkflowBudget()
        thresholds = thresholds or ReviewThresholds()
        if ctx.get("use_adaptive_thresholds", True):
            thresholds.approve_min = adaptive.thresholds_from_context(ctx, thresholds.approve_min)

        ctx, thresholds, budget, strategy = get_strategy_engine().apply_to_submit(ctx, thresholds, budget)
        allowed, reason = get_performance_governance().validate_strategy_for_execution(strategy.id)
        if not allowed:
            fallback = get_strategy_engine().get_by_slug("balanced_default")
            if fallback:
                ctx["execution_strategy_id"] = str(fallback.id)
                ctx["execution_strategy_slug"] = fallback.slug
            ctx["_governance_block"] = reason

        run = AutonomousRun(
            id=uuid4(),
            goal=goal,
            creator_id=creator_id,
            tenant_id=tenant_id,
            context=ctx,
            budget=budget,
            thresholds=thresholds,
        )
        self._runs[run.id] = run
        asyncio.create_task(self._execute(run))
        return run.id

    async def cancel(self, workflow_id: UUID) -> bool:
        run = self._runs.get(workflow_id)
        if not run or run.state in (
            AutonomousState.SUCCEEDED,
            AutonomousState.FAILED,
            AutonomousState.CANCELLED,
        ):
            return False
        run.cancelled = True
        run.state = AutonomousState.CANCELLED
        run.completed_at = datetime.now(timezone.utc)
        self._emit(run, "workflow_cancelled")
        return True

    async def approve(self, workflow_id: UUID, decision: bool, feedback: dict[str, Any] | None = None) -> bool:
        run = self._runs.get(workflow_id)
        if not run or not run.paused_for_approval or not run.approval_resume:
            return False
        resume = run.approval_resume
        run.paused_for_approval = False
        run.approval_resume = None
        run.approval_payload = None
        await resume(decision, feedback)
        return True

    # ------------------------ Execution ------------------------
    async def _execute(self, run: AutonomousRun) -> None:
        run.state = AutonomousState.PLANNING
        run.started_at = datetime.now(timezone.utc)
        self._emit(run, "workflow_started", {"goal": run.goal})

        try:
            allow = await self._check_policy(run, action="workflow_start")
            if not allow:
                run.state = AutonomousState.FAILED
                self._emit(run, "policy_denied", {"action": "workflow_start"})
                return

            memory_influence = await self._memory.gather(
                creator_id=run.creator_id,
                goal=run.goal,
                limit=12,
            )
            self._emit(
                run,
                "memory_retrieved",
                {
                    "trace_id": memory_influence.trace_id,
                    "entry_count": len(memory_influence.entries),
                    "influence_score": memory_influence.influence_score,
                    "summary": memory_influence.summary,
                },
            )

            strategist_output = await self._run_agent(
                run,
                agent_type="strategist",
                step_name="strategy",
                base_input=run.context,
                memory_influence=memory_influence,
            )
            if run.cancelled:
                return
            run.bus.post(
                from_agent="strategist",
                to_agent="trend_analyst",
                message_type=MessageType.HANDOFF,
                payload={"strategy_summary": strategist_output.get("summary", "")},
            )

            run.state = AutonomousState.ANALYZING
            trend_output = await self._run_agent(
                run,
                agent_type="trend_analyst",
                step_name="trend_analysis",
                base_input={
                    **run.context,
                    "upstream_results": {"strategic_planning": strategist_output},
                },
                memory_influence=memory_influence,
            )
            if run.cancelled:
                return
            run.bus.post(
                from_agent="trend_analyst",
                to_agent="scriptwriter",
                message_type=MessageType.HANDOFF,
                payload={
                    "top_trend": (
                        trend_output.get("top_opportunities", [{}])[0].get("name")
                        if trend_output.get("top_opportunities")
                        else None
                    ),
                },
            )

            run.state = AutonomousState.GENERATING
            script_output = await self._run_agent(
                run,
                agent_type="scriptwriter",
                step_name="script_generation",
                base_input={
                    **run.context,
                    "upstream_results": {
                        "strategic_planning": strategist_output,
                        "trend_analysis": trend_output,
                    },
                },
                memory_influence=memory_influence,
            )
            if run.cancelled:
                return

            verdict = await self._review_with_revisions(
                run,
                script_output=script_output,
                strategist_output=strategist_output,
                trend_output=trend_output,
                memory_influence=memory_influence,
            )
            if run.cancelled:
                return

            if verdict.decision == ReviewDecision.ESCALATE:
                approved = await self._request_human_approval(
                    run,
                    payload={
                        "verdict": verdict.to_dict(),
                        "script": script_output,
                    },
                )
                if not approved:
                    run.state = AutonomousState.ESCALATED
                    self._emit(run, "workflow_escalated", {"verdict": verdict.to_dict()})
                    run.completed_at = datetime.now(timezone.utc)
                    return

            if verdict.decision == ReviewDecision.REJECT:
                run.state = AutonomousState.FAILED
                self._emit(run, "workflow_rejected", {"verdict": verdict.to_dict()})
                run.completed_at = datetime.now(timezone.utc)
                return

            run.state = AutonomousState.FINALIZING
            final = await self._finalize(
                run,
                script_output=script_output,
                strategist_output=strategist_output,
                trend_output=trend_output,
                memory_influence=memory_influence,
                verdict=verdict,
            )
            run.final_output = final
            run.state = AutonomousState.SUCCEEDED
            run.completed_at = datetime.now(timezone.utc)
            self._emit(run, "workflow_completed", {"verdict": verdict.to_dict()})
        except Exception as exc:
            logger.exception("autonomous workflow %s failed", run.id)
            run.state = AutonomousState.FAILED
            run.completed_at = datetime.now(timezone.utc)
            self._emit(run, "workflow_error", {"error": str(exc)})
        finally:
            self._record_metrics(run)

    def _record_metrics(self, run: AutonomousRun) -> None:
        try:
            from app.agents.orchestration.metrics import ExecutionSample, get_execution_metrics
            from app.agents.orchestration.execution_store import get_execution_store
            from app.agents.learning.outcomes import get_outcome_learning
            from app.agents.governance.cost_governance import get_cost_governance
            from app.agents.tools import get_tool_registry

            duration_ms = 0.0
            if run.started_at and run.completed_at:
                duration_ms = (run.completed_at - run.started_at).total_seconds() * 1000
            get_execution_metrics().record_run(
                ExecutionSample(
                    workflow_run_id=run.id,
                    state=run.state.value,
                    started_at=run.started_at or datetime.now(timezone.utc),
                    completed_at=run.completed_at,
                    duration_ms=duration_ms,
                    revisions=run.revision_count,
                    tokens=run.budget.tokens_used,
                    cost=run.budget.cost_used,
                )
            )
            get_execution_store().capture_from_run(run)
            learning = get_outcome_learning()
            learning.record_from_run(run)
            learning.ingest_tool_metrics(get_tool_registry().get_metrics())
            get_cost_governance().record_from_run(run)
            from app.agents.optimization.intelligence_hub import get_intelligence_hub
            from app.agents.governance.performance_governance import get_performance_governance

            get_intelligence_hub().record_run_outcome(run)
            eff = learning.workflow_effectiveness()
            if eff.get("sample_size", 0) >= 5:
                get_performance_governance().check_regression(
                    float(eff.get("success_rate") or 0),
                    0.7,
                )
            get_performance_governance().detect_runaway(
                concurrent_runs=len(
                    [
                        r
                        for r in self._runs.values()
                        if r.state.value not in ("SUCCEEDED", "FAILED", "CANCELLED", "ESCALATED")
                    ]
                ),
            )
        except Exception:
            pass

    async def _run_agent(
        self,
        run: AutonomousRun,
        *,
        agent_type: str,
        step_name: str,
        base_input: dict[str, Any],
        memory_influence: MemoryInfluence,
    ) -> dict[str, Any]:
        if run.cancelled:
            return {}

        allow = await self._check_policy(run, action="agent_execute", agent_id=agent_type)
        if not allow:
            self._emit(run, "agent_skipped", {"agent_id": agent_type, "reason": "policy_denied"})
            return {}

        self._emit(run, "agent_started", {"agent_id": agent_type, "step": step_name})
        agent = self._agent_router.resolve(agent_type)

        merged_context = {
            **base_input,
            "memory_influence": memory_influence.to_dict(),
            "creator_style_hints": memory_influence.style_hints,
            "audience_hints": memory_influence.audience_hints,
            "success_patterns": memory_influence.success_patterns,
            "failure_patterns": memory_influence.failure_patterns,
        }

        agent_input = AgentInput(
            goal=run.goal,
            context=merged_context,
            creator_id=run.creator_id,
            workflow_run_id=run.id,
            parent_task_id=uuid4(),
        )

        try:
            output = await agent.execute(agent_input)
        except Exception as exc:
            self._policy.register_failure(f"{run.id}:{agent_type}")
            self._emit(run, "agent_failed", {"agent_id": agent_type, "error": str(exc)})
            raise

        # Approximate token charge based on result size
        size_estimate = len(str(output.result)) // 4
        self._policy.charge(run.budget, tokens=size_estimate, cost=size_estimate / 1000.0 * 0.001)

        self._emit(
            run,
            "agent_completed",
            {
                "agent_id": agent_type,
                "step": step_name,
                "confidence": output.confidence_score,
                "duration_ms": output.duration_ms,
                "retries_used": output.retries_used,
                "result_summary": _summarize_result(output.result),
            },
        )
        return output.result

    async def _review_with_revisions(
        self,
        run: AutonomousRun,
        *,
        script_output: dict[str, Any],
        strategist_output: dict[str, Any],
        trend_output: dict[str, Any],
        memory_influence: MemoryInfluence,
    ) -> ReviewVerdict:
        """Drive the autonomous revision loop."""
        run.state = AutonomousState.REVIEWING
        current_script = script_output
        verdict: ReviewVerdict | None = None

        while True:
            review_output = await self._run_agent(
                run,
                agent_type="reviewer",
                step_name="quality_review",
                base_input={
                    "review_type": "full",
                    "upstream_results": {
                        "script_draft": current_script,
                        "strategic_planning": strategist_output,
                        "trend_analysis": trend_output,
                    },
                },
                memory_influence=memory_influence,
            )

            verdict = synthesize_review_verdict(
                review_output,
                revision_count=run.revision_count,
                thresholds=run.thresholds,
            )
            run.last_verdict = verdict
            self._emit(run, "review_verdict", verdict.to_dict())
            run.bus.post(
                from_agent="reviewer",
                to_agent="orchestrator",
                message_type=MessageType.REVIEW_RESULT,
                payload=verdict.to_dict(),
            )

            if verdict.decision == ReviewDecision.APPROVED:
                return verdict
            if verdict.decision in (ReviewDecision.REJECT, ReviewDecision.ESCALATE):
                return verdict

            allow = await self._check_policy(run, action="revision")
            if not allow:
                verdict = ReviewVerdict(
                    decision=ReviewDecision.ESCALATE,
                    overall_score=verdict.overall_score,
                    suggestions=verdict.suggestions,
                    issues=verdict.issues,
                    confidence=verdict.confidence,
                    reasoning="Revision budget exhausted by policy",
                    metadata={"revision_count": run.revision_count},
                )
                run.last_verdict = verdict
                self._emit(run, "revision_budget_exhausted", verdict.to_dict())
                return verdict

            run.state = AutonomousState.REVISING
            self._policy.charge(run.budget, revisions=1)
            run.revision_count += 1
            run.bus.post(
                from_agent="reviewer",
                to_agent="scriptwriter",
                message_type=MessageType.REVISION_REQUEST,
                payload={"feedback": "; ".join(verdict.suggestions), "verdict": verdict.to_dict()},
            )
            self._emit(
                run,
                "revision_requested",
                {
                    "revision_count": run.revision_count,
                    "suggestions": verdict.suggestions,
                    "issues": verdict.issues,
                },
            )

            current_script = await self._apply_revision(
                run,
                current_script=current_script,
                verdict=verdict,
                trend_output=trend_output,
            )

    async def _apply_revision(
        self,
        run: AutonomousRun,
        *,
        current_script: dict[str, Any],
        verdict: ReviewVerdict,
        trend_output: dict[str, Any],
    ) -> dict[str, Any]:
        """Use the rewrite + optimize tools to materially change the script."""
        tool_ctx = ToolExecutionContext(
            workflow_run_id=run.id,
            agent_id="scriptwriter",
            creator_id=run.creator_id,
            tenant_id=run.tenant_id,
            permissions=["all"],
            metadata={"revision": run.revision_count},
        )
        feedback = "; ".join(verdict.suggestions) or verdict.reasoning

        rewrite_result = await self._tools.execute(
            "rewrite_script",
            {"script": current_script, "feedback": feedback},
            context=tool_ctx,
        )
        self._policy.charge(run.budget, tool_calls=1)
        self._emit(
            run,
            "tool_called",
            {
                "tool": "rewrite_script",
                "success": rewrite_result.success,
                "duration_ms": rewrite_result.duration_ms,
            },
        )

        new_script = rewrite_result.data.get("script") if rewrite_result.success else current_script

        optimize_result = await self._tools.execute(
            "optimize_retention",
            {"script": new_script, "issues": verdict.issues},
            context=tool_ctx,
        )
        self._policy.charge(run.budget, tool_calls=1)
        self._emit(
            run,
            "tool_called",
            {
                "tool": "optimize_retention",
                "success": optimize_result.success,
                "duration_ms": optimize_result.duration_ms,
            },
        )
        if optimize_result.success:
            new_script = optimize_result.data.get("script", new_script)

        return new_script or current_script

    async def _finalize(
        self,
        run: AutonomousRun,
        *,
        script_output: dict[str, Any],
        strategist_output: dict[str, Any],
        trend_output: dict[str, Any],
        memory_influence: MemoryInfluence,
        verdict: ReviewVerdict,
    ) -> dict[str, Any]:
        tool_ctx = ToolExecutionContext(
            workflow_run_id=run.id,
            agent_id="memory_agent",
            creator_id=run.creator_id,
            tenant_id=run.tenant_id,
            permissions=["all"],
        )

        # Compute engagement + virality + alignment for traceable scoring
        engagement = await self._tools.execute(
            "engagement_prediction", {"content": script_output}, context=tool_ctx
        )
        virality = await self._tools.execute(
            "virality_score",
            {
                "content": script_output,
                "trend": (trend_output.get("top_opportunities", [{}])[0] if trend_output.get("top_opportunities") else {}),
            },
            context=tool_ctx,
        )
        self._policy.charge(run.budget, tool_calls=2)

        # Record learnings into memory
        memory_id = await self._memory.record_learning(
            agent_id="autonomous_runtime",
            category="content_patterns",
            content=(
                f"Workflow {run.id} succeeded with verdict {verdict.decision.value} "
                f"(score={verdict.overall_score:.2f}). Revisions={run.revision_count}. "
                f"Goal={run.goal[:120]}"
            ),
            importance=min(0.95, 0.6 + verdict.overall_score * 0.3),
        )

        self._emit(run, "memory_updated", {"memory_id": memory_id})

        return {
            "script": script_output,
            "strategy": strategist_output,
            "trends": trend_output,
            "review": verdict.to_dict(),
            "engagement": engagement.data if engagement.success else None,
            "virality": virality.data if virality.success else None,
            "memory_influence": memory_influence.to_dict(),
            "revisions_used": run.revision_count,
        }

    async def _request_human_approval(
        self, run: AutonomousRun, *, payload: dict[str, Any]
    ) -> bool:
        """Pause workflow and await human approval/rejection."""
        run.state = AutonomousState.AWAITING_APPROVAL
        run.paused_for_approval = True
        run.approval_payload = payload

        future: asyncio.Future[bool] = asyncio.get_event_loop().create_future()

        async def resume(decision: bool, _feedback: dict[str, Any] | None) -> None:
            if not future.done():
                future.set_result(decision)

        run.approval_resume = resume
        self._emit(run, "approval_requested", {"payload_keys": list(payload.keys())})
        try:
            return await asyncio.wait_for(future, timeout=run.budget.max_workflow_duration_s)
        except asyncio.TimeoutError:
            run.paused_for_approval = False
            self._emit(run, "approval_timeout", {})
            return False

    async def _check_policy(
        self,
        run: AutonomousRun,
        *,
        action: str,
        agent_id: str | None = None,
        tool_name: str | None = None,
    ) -> bool:
        decision = await self._policy.evaluate(
            ExecutionContext(
                action=action,
                workflow_run_id=run.id,
                agent_id=agent_id,
                tenant_id=run.tenant_id,
                creator_id=run.creator_id,
                tool_name=tool_name,
                budget=run.budget,
            )
        )
        self._emit(run, "policy_decision", {"action": action, "outcome": decision.outcome.value, "reason": decision.reason})
        if decision.outcome == PolicyOutcome.ALLOW:
            return True
        if decision.outcome == PolicyOutcome.REQUIRE_APPROVAL:
            return await self._request_human_approval(run, payload={"reason": decision.reason})
        return False

    def _emit(self, run: AutonomousRun, event_type: str, data: dict[str, Any] | None = None, agent_id: str | None = None) -> None:
        event = WorkflowEvent(
            workflow_run_id=run.id,
            event_type=event_type,
            data=data or {},
            agent_id=agent_id,
        )
        run.events.append(event)
        for handler in list(self._event_handlers):
            try:
                handler(event)
            except Exception:
                continue


def _summarize_result(result: dict[str, Any]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for key, value in list(result.items())[:8]:
        if isinstance(value, dict):
            summary[key] = {k: type(v).__name__ for k, v in list(value.items())[:3]}
        elif isinstance(value, list):
            summary[key] = f"<list len={len(value)}>"
        else:
            summary[key] = value
    return summary


_runtime_singleton: AutonomousCreatorRuntime | None = None


def get_autonomous_runtime() -> AutonomousCreatorRuntime:
    global _runtime_singleton
    if _runtime_singleton is None:
        _runtime_singleton = AutonomousCreatorRuntime()
    return _runtime_singleton

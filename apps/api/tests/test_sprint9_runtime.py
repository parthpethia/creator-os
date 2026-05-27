"""Sprint 9: integration tests for the autonomous runtime.

These tests exercise the new tools, model router, policy engine, memory
influence, and the full review-loop driven workflow without touching external
APIs.
"""
import asyncio
from uuid import uuid4

import pytest

from app.agents.models import get_model_router, ModelCapability
from app.agents.orchestration.autonomous_runtime import (
    AutonomousCreatorRuntime,
    AutonomousState,
)
from app.agents.orchestration.review_loop import (
    ReviewDecision,
    ReviewThresholds,
    synthesize_review_verdict,
)
from app.agents.orchestration.workflow_templates import list_templates, get_template
from app.agents.policy import (
    ExecutionContext,
    PolicyEngine,
    PolicyOutcome,
    WorkflowBudget,
)
from app.agents.tools import ToolExecutionContext, get_tool_registry


@pytest.mark.asyncio
async def test_tool_registry_executes_tools():
    registry = get_tool_registry()
    ctx = ToolExecutionContext(agent_id="test", permissions=["all"])
    result = await registry.execute(
        "trend_search",
        {"niche": "tech", "platform": "tiktok", "limit": 3},
        context=ctx,
    )
    assert result.success
    assert isinstance(result.data, dict)
    assert "trends" in result.data
    assert len(result.data["trends"]) > 0


@pytest.mark.asyncio
async def test_script_tools_generate_structure():
    registry = get_tool_registry()
    ctx = ToolExecutionContext(agent_id="test", permissions=["all"])

    hook = await registry.execute(
        "generate_hook",
        {"topic": "AI productivity", "technique": "contrarian"},
        context=ctx,
    )
    assert hook.success
    assert "text" in hook.data
    assert hook.data["estimated_strength"] >= 0.6

    script = await registry.execute(
        "generate_script",
        {"platform": "tiktok", "topic": "AI productivity", "trend": {"name": "AI"}},
        context=ctx,
    )
    assert script.success
    assert "script" in script.data
    assert script.data["script"]["hook"]
    assert script.data["metadata"]["hook_strength"] > 0


@pytest.mark.asyncio
async def test_analytics_tools_scoring():
    registry = get_tool_registry()
    ctx = ToolExecutionContext(agent_id="test", permissions=["all"])
    content = {
        "script": {
            "hook": {"text": "Stop scrolling. This will change everything."},
            "cta": {"text": "Save this."},
        },
        "metadata": {"hook_strength": 0.85, "estimated_retention_score": 0.8},
    }
    eng = await registry.execute("engagement_prediction", {"content": content}, context=ctx)
    assert eng.success
    assert 0 <= eng.data["engagement_score"] <= 1


@pytest.mark.asyncio
async def test_model_router_route_returns_handle():
    router = get_model_router()
    handle = await router.route(
        task_type="script_generation",
        complexity="medium",
        latency_budget_ms=4000,
    )
    assert handle.descriptor is not None
    assert ModelCapability.CREATIVITY in handle.descriptor.capabilities


@pytest.mark.asyncio
async def test_policy_engine_allow_and_deny():
    engine = PolicyEngine()
    budget = WorkflowBudget(max_tool_calls=1)
    allow = await engine.evaluate(
        ExecutionContext(action="tool_call", budget=budget)
    )
    assert allow.outcome == PolicyOutcome.ALLOW

    budget.tool_calls_used = 1
    deny = await engine.evaluate(
        ExecutionContext(action="tool_call", budget=budget)
    )
    assert deny.outcome == PolicyOutcome.DENY


def test_review_decision_threshold_logic():
    review = {"overall_score": 0.9, "suggestions": []}
    verdict = synthesize_review_verdict(review, revision_count=0)
    assert verdict.decision == ReviewDecision.APPROVED

    review = {"overall_score": 0.6, "suggestions": [{"message": "Critical fix"}]}
    verdict = synthesize_review_verdict(review, revision_count=0)
    assert verdict.decision == ReviewDecision.REVISE

    verdict = synthesize_review_verdict(
        {"overall_score": 0.6, "suggestions": []},
        revision_count=3,
        thresholds=ReviewThresholds(max_revisions=3),
    )
    assert verdict.decision == ReviewDecision.ESCALATE


def test_workflow_templates_present():
    templates = list_templates()
    template_ids = {t["template_id"] for t in templates}
    assert {"viral_content_pipeline", "trend_research_pipeline"} <= template_ids
    viral = get_template("viral_content_pipeline")
    assert viral is not None
    assert "scriptwriter" in viral.agents


@pytest.mark.asyncio
async def test_autonomous_runtime_end_to_end():
    runtime = AutonomousCreatorRuntime()
    workflow_id = await runtime.submit(
        goal="Create a TikTok script about AI productivity for creators",
        creator_id=uuid4(),
        context={"platform": "tiktok", "niche": "tech"},
        budget=WorkflowBudget(max_revisions=2, max_tool_calls=80),
        thresholds=ReviewThresholds(approve_min=0.7, revise_min=0.5, max_revisions=2),
    )

    # Wait up to 15 seconds for the workflow to reach a terminal state.
    for _ in range(150):
        run = runtime.get_run(workflow_id)
        assert run is not None
        if run.state in (
            AutonomousState.SUCCEEDED,
            AutonomousState.FAILED,
            AutonomousState.ESCALATED,
            AutonomousState.CANCELLED,
        ):
            break
        await asyncio.sleep(0.1)

    run = runtime.get_run(workflow_id)
    assert run is not None
    assert run.state in (
        AutonomousState.SUCCEEDED,
        AutonomousState.ESCALATED,
        AutonomousState.FAILED,
    )
    assert run.last_verdict is not None
    if run.state == AutonomousState.SUCCEEDED:
        assert run.final_output is not None
        assert "script" in run.final_output
        assert "memory_influence" in run.final_output
        assert "review" in run.final_output

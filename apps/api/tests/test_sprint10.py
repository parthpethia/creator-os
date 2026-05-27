"""Sprint 10 integration tests."""
import asyncio
from uuid import uuid4

import pytest

from app.agents.evaluation.tournament import compare_candidates, rank_outputs, tournament_select
from app.agents.governance.cost_governance import get_cost_governance
from app.agents.learning.outcomes import get_outcome_learning
from app.agents.orchestration.autonomous_runtime import AutonomousCreatorRuntime, AutonomousState
from app.agents.orchestration.execution_store import get_execution_store
from app.agents.orchestration.replay_fork import ReplayForkService
from app.agents.orchestration.review_loop import ReviewThresholds
from app.agents.policy import WorkflowBudget
from app.agents.shared.memory.health import get_memory_health_service


@pytest.mark.asyncio
async def test_replay_and_fork():
    runtime = AutonomousCreatorRuntime()
    wf_id = await runtime.submit(
        goal="Create TikTok script about productivity",
        creator_id=uuid4(),
        context={"platform": "tiktok"},
        budget=WorkflowBudget(max_revisions=1),
        thresholds=ReviewThresholds(approve_min=0.7, max_revisions=1),
    )
    for _ in range(150):
        run = runtime.get_run(wf_id)
        if run.state in (AutonomousState.SUCCEEDED, AutonomousState.FAILED, AutonomousState.ESCALATED):
            break
        await asyncio.sleep(0.1)

    service = ReplayForkService(runtime)
    replay = service.replay(wf_id)
    assert replay.get("replayable") is True
    assert replay.get("snapshot")

    child_id = await service.fork(
        wf_id,
        overrides={"thresholds": {"approve_min": 0.75}, "context": {"platform": "shorts"}},
    )
    assert child_id != wf_id
    lineage = service.lineage(wf_id)
    assert len(lineage) >= 1


@pytest.mark.asyncio
async def test_execution_diff():
    store = get_execution_store()
    from app.agents.orchestration.autonomous_runtime import AutonomousRun, AutonomousState

    run_a = AutonomousRun(
        id=uuid4(),
        goal="A",
        creator_id=None,
        tenant_id=None,
        context={},
        state=AutonomousState.SUCCEEDED,
        budget=WorkflowBudget(),
    )
    run_a.budget.cost_used = 0.01
    run_a.final_output = {"review": {"overall_score": 0.8}}
    snap_a = store.capture_from_run(run_a)

    run_b = AutonomousRun(
        id=uuid4(),
        goal="B",
        creator_id=None,
        tenant_id=None,
        context={},
        state=AutonomousState.SUCCEEDED,
        budget=WorkflowBudget(),
    )
    run_b.budget.cost_used = 0.02
    run_b.final_output = {"review": {"overall_score": 0.9}}
    snap_b = store.capture_from_run(run_b)
    diff = store.compare_snapshots(snap_a.id, snap_b.id)
    assert diff.cost_delta_usd == pytest.approx(0.01, abs=0.001)


@pytest.mark.asyncio
async def test_tournament():
    c1 = {"script": {"hook": {"text": "Stop scrolling"}}, "metadata": {"hook_strength": 0.9, "estimated_retention_score": 0.8}}
    c2 = {"script": {"hook": {"text": "Hello"}}, "metadata": {"hook_strength": 0.5, "estimated_retention_score": 0.5}}
    cmp = await compare_candidates(c1, c2)
    assert cmp["winner"] == "a"
    rank = await rank_outputs([c2, c1])
    assert rank["best_index"] == 1
    tour = await tournament_select([c1, c2])
    assert tour["winner_index"] in (0, 1)


@pytest.mark.asyncio
async def test_learning_and_cost():
    learning = get_outcome_learning()
    learning.record_feedback(workflow_run_id=uuid4(), creator_id=None, rating=4.5)
    insights = learning.reinforcement_insights()
    assert "adaptive_thresholds" in insights
    forecast = get_cost_governance().forecast()
    assert forecast["estimated_usd"] > 0


@pytest.mark.asyncio
async def test_memory_health():
    health = await get_memory_health_service().assess()
    assert "entry_count" in health
    assert "recommendations" in health

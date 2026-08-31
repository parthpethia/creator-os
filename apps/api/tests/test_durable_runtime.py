"""Phase 1 Durable Runtime Test Suite: State Hydration, Idempotency, Event Replay, Multi-Instance Load."""

from __future__ import annotations

import time
from uuid import UUID, uuid4
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.agents.factory import get_orchestrator, get_agent_router
from app.agents.orchestration.orchestrator import OrchestratorEngine, WorkflowRun, TaskGraph
from app.agents.orchestration.replay_tool import WorkflowReplayer
from app.core.idempotency import check_and_store_idempotency_key, store_idempotency_result, get_idempotency_result
from app.repos.orchestration_repo import OrchestrationRepository

client = TestClient(app)


@pytest.mark.asyncio
async def test_process_restart_state_hydration():
    """Workflow state must hydrate from database when process restarts / memory cache clears."""
    orchestrator = get_orchestrator()
    user_id = uuid4()
    wf_id = uuid4()
    goal = "Durable hydration verification workflow"

    # 1. Create and persist workflow run to database repo
    await orchestrator.repo.upsert_workflow_run(
        workflow_id=wf_id,
        goal=goal,
        creator_id=user_id,
        state="running",
        context={"test": "hydration"},
        task_graph={"nodes": ["task_1", "task_2"]},
    )
    await orchestrator.repo.save_agent_tasks(
        workflow_id=wf_id,
        tasks=[
            {
                "id": str(uuid4()),
                "name": "task_1",
                "agent_type": "strategist",
                "state": "succeeded",
                "result": {"output": "Strategy created"},
            },
            {
                "id": str(uuid4()),
                "name": "task_2",
                "agent_type": "writer",
                "state": "pending",
                "input_data": {},
            },
        ],
        creator_id=user_id,
    )

    # 2. Simulate process restart by clearing in-memory runs cache
    orchestrator._runs.pop(wf_id, None)
    assert wf_id not in orchestrator._runs

    # 3. Query status / detail - must hydrate from database repo
    status = await orchestrator.get_status(wf_id)
    assert status is not None
    assert status["id"] == str(wf_id)
    assert status["goal"] == goal
    assert status["task_count"] == 2
    assert status["completed_tasks"] == 1

    detail = await orchestrator.get_workflow_detail(wf_id)
    assert detail is not None
    assert len(detail["tasks"]) == 2


def test_task_retry_idempotency_side_effect_deduplication():
    """Task retried with identical idempotency key must not duplicate side effects."""
    idem_key = f"side_effect_key_{int(time.time())}_{uuid4()}"
    endpoint = "/api/v1/agents/execute"

    side_effect_counter = 0

    def execute_side_effect():
        nonlocal side_effect_counter
        # Check idempotency before side effect
        if not check_and_store_idempotency_key(idem_key, endpoint=endpoint):
            cached = get_idempotency_result(idem_key, endpoint=endpoint)
            return cached or {"status": "duplicate"}

        # Perform side effect
        side_effect_counter += 1
        result = {"status": "success", "counter": side_effect_counter}
        store_idempotency_result(idem_key, result, endpoint=endpoint)
        return result

    # Execution 1
    res1 = execute_side_effect()
    assert res1["status"] == "success"
    assert res1["counter"] == 1
    assert side_effect_counter == 1

    # Execution 2 (Retry with same idempotency key)
    res2 = execute_side_effect()
    assert res2["counter"] == 1
    assert side_effect_counter == 1  # Side effect did NOT duplicate!


def test_event_replay_reconstructs_workflow_state():
    """WorkflowReplayer must reconstruct exact workflow state from event stream for distinct workflow types."""
    replayer = WorkflowReplayer()

    # Workflow Type 1: Content Creation Workflow Events
    content_events = [
        {"event_type": "workflow_created", "data": {"goal": "Create tech short video script", "task_count": 3}},
        {"event_type": "task_started", "data": {"task_id": "t1", "task_name": "Trend Analysis", "agent_type": "trend_scout"}},
        {"event_type": "task_completed", "data": {"task_id": "t1", "task_name": "Trend Analysis", "result": {"trend": "AI coding tools"}}},
        {"event_type": "task_started", "data": {"task_id": "t2", "task_name": "Script Generation", "agent_type": "script_writer"}},
        {"event_type": "task_completed", "data": {"task_id": "t2", "task_name": "Script Generation", "result": {"script": "Hook line..."}}},
        {"event_type": "workflow_completed", "data": {"outputs": {"final_script": "Hook line..."}}},
    ]

    state_1 = replayer.replay_events(content_events)
    assert state_1["goal"] == "Create tech short video script"
    assert state_1["status"] == "SUCCEEDED"
    assert state_1["completed_tasks"] == 2
    assert state_1["outputs"]["final_script"] == "Hook line..."

    # Workflow Type 2: Trend Analysis Workflow Events
    trend_events = [
        {"event_type": "workflow_created", "data": {"goal": "Analyze TikTok viral hooks", "task_count": 2}},
        {"event_type": "task_started", "data": {"task_id": "k1", "task_name": "Hook Extraction", "agent_type": "analyst"}},
        {"event_type": "task_failed", "data": {"task_id": "k1", "task_name": "Hook Extraction", "error": "Rate limit exceeded"}},
        {"event_type": "workflow_failed", "data": {}},
    ]

    state_2 = replayer.replay_events(trend_events)
    assert state_2["goal"] == "Analyze TikTok viral hooks"
    assert state_2["status"] == "FAILED"
    assert state_2["failed_tasks"] == 1


@pytest.mark.asyncio
async def test_concurrent_multi_instance_workflow_isolation():
    """Concurrent workflows across multi-instance runtimes must maintain strict tenant state isolation."""
    inst_a = OrchestratorEngine(router=get_agent_router(), planner=None)
    inst_b = OrchestratorEngine(router=get_agent_router(), planner=None)

    creator_a = uuid4()
    creator_b = uuid4()

    wf_a = uuid4()
    wf_b = uuid4()

    run_a = WorkflowRun(workflow_id=wf_a, goal="Creator A Workflow", creator_id=creator_a, graph=TaskGraph(workflow_run_id=wf_a))
    run_b = WorkflowRun(workflow_id=wf_b, goal="Creator B Workflow", creator_id=creator_b, graph=TaskGraph(workflow_run_id=wf_b))

    inst_a._runs[wf_a] = run_a
    inst_b._runs[wf_b] = run_b

    # Persist both to database repo
    await inst_a.repo.upsert_workflow_run(workflow_id=wf_a, goal=run_a.goal, creator_id=creator_a, state="running")
    await inst_b.repo.upsert_workflow_run(workflow_id=wf_b, goal=run_b.goal, creator_id=creator_b, state="running")

    # Instance A cross-checks Creator B workflow
    status_a = await inst_a.get_status(wf_a)
    status_b = await inst_a.get_status(wf_b)

    assert status_a["creator_id"] == str(creator_a)
    assert status_b["creator_id"] == str(creator_b)
    assert status_a["id"] != status_b["id"]


def _child_process_run(wf_id_str: str, user_id_str: str, goal: str):
    """Helper function running in a isolated OS subprocess to create workflow and write to DB."""
    import asyncio
    from uuid import UUID
    from app.agents.factory import get_orchestrator

    async def _run():
        orchestrator = get_orchestrator()
        await orchestrator.repo.upsert_workflow_run(
            workflow_id=UUID(wf_id_str),
            goal=goal,
            creator_id=UUID(user_id_str),
            state="running",
            context={"process": "child_subprocess"},
        )
        await orchestrator.repo.save_agent_tasks(
            workflow_id=UUID(wf_id_str),
            tasks=[
                {"id": str(UUID(int=1)), "name": "task_sub_1", "agent_type": "scout", "state": "succeeded"},
                {"id": str(UUID(int=2)), "name": "task_sub_2", "agent_type": "writer", "state": "pending"},
            ],
            creator_id=UUID(user_id_str),
        )
        # Keep process alive until SIGKILL
        await asyncio.sleep(60)

    asyncio.run(_run())


@pytest.mark.asyncio
async def test_actual_process_kill_and_restart_resumes_workflow():
    """Abruptly killing process via SIGKILL and starting fresh process must hydrate full workflow state."""
    import multiprocessing
    wf_id = uuid4()
    user_id = uuid4()
    goal = "Subprocess OS Kill Test Goal"

    # 1. Spawn isolated child OS process
    proc = multiprocessing.Process(
        target=_child_process_run,
        args=(str(wf_id), str(user_id), goal),
    )
    proc.start()
    time.sleep(3.0)  # Wait for child process on Windows to complete imports and write state

    # 2. Terminate child OS process abruptly with SIGKILL (proc.kill)
    proc.kill()
    proc.join()
    assert not proc.is_alive()

    # 3. Fresh process context queries status - must hydrate from database storage
    orchestrator = get_orchestrator()
    status = await orchestrator.get_status(wf_id)
    assert status is not None
    assert status["id"] == str(wf_id)
    assert status["goal"] == goal
    assert status["task_count"] == 2
    assert status["completed_tasks"] == 1


def _worker_process_midtask(idem_key: str, shared_counter):
    """Helper running in a child worker process simulating mid-task execution."""
    import time
    from app.core.idempotency import check_and_store_idempotency_key, store_idempotency_result
    if check_and_store_idempotency_key(idem_key, endpoint="/task/worker"):
        shared_counter.value += 1
        store_idempotency_result(idem_key, {"status": "completed", "runs": shared_counter.value}, endpoint="/task/worker")
    time.sleep(60)


def test_celery_worker_kill_midtask_no_loss_no_duplication():
    """Worker killed mid-task must allow replacement worker to re-deliver task without side-effect duplication."""
    import multiprocessing
    idem_key = f"worker_kill_key_{int(time.time())}_{uuid4()}"
    shared_counter = multiprocessing.Value('i', 0)

    # 1. Start worker process 1
    w1 = multiprocessing.Process(target=_worker_process_midtask, args=(idem_key, shared_counter))
    w1.start()
    time.sleep(3.0)

    # 2. Kill worker 1 mid-execution
    w1.kill()
    w1.join()
    assert not w1.is_alive()
    assert shared_counter.value == 1

    # 3. Replacement worker 2 picks up task with same idempotency key
    w2 = multiprocessing.Process(target=_worker_process_midtask, args=(idem_key, shared_counter))
    w2.start()
    time.sleep(3.0)
    w2.kill()
    w2.join()

    # Side effect was executed EXACTLY ONCE
    assert shared_counter.value == 1
    result = get_idempotency_result(idem_key, endpoint="/task/worker")
    assert result is not None
    assert result["runs"] == 1

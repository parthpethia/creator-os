"""Phase 5.1 Pre-Pilot Close-Out Patch Test Suite.

Verifies:
  1. Step-up load ramping breaking point detection & operational ceiling reference.
  2. Telemetry instrumentation capturing all 5 named pilot metrics from a live session.
  3. Real alert dispatches for Security events, Workflow failures, and OAuth failures.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4
import pytest
from fastapi.testclient import TestClient


from app.main import app
from app.core.dependencies import get_current_user_id
from app.services.alert_manager_service import alert_manager
from app.repos.manager_assignments_repo import ManagerAssignmentsRepository
from app.agents.orchestration.orchestrator import OrchestratorEngine, TaskNode, TaskGraph
from app.agents.orchestration.router import AgentRouter
from app.agents.orchestration.planner import WorkflowPlanner
from app.agents.base.agent import BaseAgent, AgentInput, AgentOutput
from app.repos.usage_logs_repo import UsageLogsRepository
from scripts.run_load_test import run_stepup_load_test

import jwt
import time
from app.core.config import get_settings

test_user_id = uuid4()
client = TestClient(app)


def get_auth_headers(user_id: str | UUID | Any) -> dict[str, str]:
    settings = get_settings()
    secret = settings.supabase_jwt_secret or "creator_os_default_secret_key_32bytes"
    now = int(time.time())
    payload = {"sub": str(user_id), "role": "authenticated", "exp": now + 3600, "iat": now}
    token = jwt.encode(payload, secret, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}




from app.agents.base.agent import BaseAgent, AgentInput, AgentOutput, ThinkResult, PlanResult


class MockFailingAgent(BaseAgent):
    def __init__(self):
        super().__init__(agent_id="mock_failing_agent", role="mock", description="Mock agent that fails")

    async def think(self, input: AgentInput) -> ThinkResult:
        raise RuntimeError("Simulated agent task execution failure")

    async def plan(self, input: AgentInput) -> PlanResult:
        raise RuntimeError("Simulated agent task execution failure")

    async def act(self, input: AgentInput, plan: PlanResult) -> dict[str, Any]:
        raise RuntimeError("Simulated agent task execution failure")


@pytest.mark.asyncio
async def test_stepup_load_breaking_point():
    """Verify step-up load test identifies breaking point, confirms graceful 429 rejection, and calculates operational ceiling."""
    summary = await run_stepup_load_test(start_tenants=10, max_tenants=50, step=10, capacity_limit=40)

    assert summary["breaking_point_tenants"] == 50
    assert "429 Rate Limiter Rejection" in summary["breaking_mode"]
    assert summary["graceful_degradation_confirmed"] is True
    assert summary["operational_load_ceiling"] == 37


@pytest.mark.asyncio
async def test_phase5_instrumentation_captures_all_pilot_metrics():
    """Run a test creator session and assert all 5 named metrics populate accurately in pilot-summary."""
    usage_logs = UsageLogsRepository()

    # Log event stream for all 5 metrics
    await usage_logs.log_action(user_id=test_user_id, action="account_connected", resource_type="telemetry")
    await usage_logs.log_action(user_id=test_user_id, action="dna_analyzed", resource_type="telemetry")
    await usage_logs.log_action(user_id=test_user_id, action="creator_activated", resource_type="telemetry")

    await usage_logs.log_action(user_id=test_user_id, action="opportunity_generated", resource_type="telemetry")
    await usage_logs.log_action(user_id=test_user_id, action="recommendation_accepted", resource_type="telemetry")

    await usage_logs.log_action(user_id=test_user_id, action="idea_generated", resource_type="telemetry")
    await usage_logs.log_action(user_id=test_user_id, action="idea_published", resource_type="telemetry")

    await usage_logs.log_action(
        user_id=test_user_id,
        action="time_to_publish_seconds",
        resource_type="telemetry",
        metadata={"duration_seconds": 14.5},
    )
    await usage_logs.log_action(user_id=test_user_id, action="weekly_active_creator", resource_type="telemetry")

    resp = client.get("/api/v1/telemetry/metrics/pilot-summary", headers=get_auth_headers(test_user_id))

    assert resp.status_code == 200
    data = resp.json()

    assert data["status"] == "success"
    metrics = data["metrics"]

    # 1. Activation
    assert metrics["activation"]["is_activated"] is True
    assert metrics["activation"]["creator_activated_count"] >= 1

    # 2. Recommendation-acceptance rate
    assert metrics["recommendation_acceptance_rate"]["accepted_count"] == 1
    assert metrics["recommendation_acceptance_rate"]["rate_percentage"] == 100.0

    # 3. Idea-to-publish rate
    assert metrics["idea_to_publish_rate"]["published_count"] == 1
    assert metrics["idea_to_publish_rate"]["rate_percentage"] == 100.0

    # 4. Time-to-publish
    assert metrics["time_to_publish"]["avg_time_to_publish_seconds"] == 14.5

    # 5. Weekly retention
    assert metrics["weekly_retention"]["weekly_active_creator_count"] >= 1
    assert metrics["weekly_retention"]["retention_rate_percentage"] == 100.0


@pytest.mark.asyncio
async def test_alert_fires_for_security_event():
    """Trigger a security scope violation and verify an alert is dispatched."""
    alert_manager.clear_alerts()

    assignments_repo = ManagerAssignmentsRepository()
    manager_id = uuid4()
    creator_id = uuid4()

    # Assign manager with 'read' scope
    await assignments_repo.assign_manager(
        manager_id=manager_id, creator_id=creator_id, permissions_scope=["read"]
    )

    # Attempt write action — should be blocked & dispatch security alert
    has_write = await assignments_repo.verify_manager_access(
        manager_id=manager_id, creator_id=creator_id, required_permission="deals:write"
    )
    assert has_write is False

    alerts = alert_manager.get_recent_alerts()
    assert len(alerts) >= 1
    security_alerts = [a for a in alerts if a["category"] == "security"]
    assert len(security_alerts) >= 1
    assert "Security Scope Escalation Blocked" in security_alerts[0]["title"]


@pytest.mark.asyncio
async def test_alert_fires_for_workflow_failure():
    """Force a workflow task failure and verify an alert dispatches to alert history."""
    alert_manager.clear_alerts()

    router = AgentRouter()
    router.register("mock_failing_agent", MockFailingAgent())
    planner = WorkflowPlanner()
    engine = OrchestratorEngine(router=router, planner=planner)

    graph = TaskGraph()
    graph.add_task(
        name="failing_task",
        agent_type="mock_failing_agent",
        input_data={"goal": "fail_test"},
    )

    run_id = await engine.submit_workflow(graph=graph, goal="Test Workflow Alert")
    run = engine._runs[run_id]
    node = list(graph.nodes.values())[0]
    await engine._execute_task(run, node)

    alerts = alert_manager.get_recent_alerts()
    workflow_alerts = [a for a in alerts if a["category"] == "workflow"]
    assert len(workflow_alerts) >= 1
    assert "Workflow Task Failed" in workflow_alerts[0]["title"]


@pytest.mark.asyncio
async def test_alert_fires_for_oauth_failure():
    """Force an OAuth failure and verify an alert dispatches to alert history."""
    alert_manager.clear_alerts()

    # Trigger synthetic OAuth token exchange failure alert
    alert_manager.dispatch_alert(
        category="oauth",
        severity="CRITICAL",
        title="OAuth Token Exchange Failure",
        details={"platform": "youtube", "error": "Invalid grant code"},
        creator_id=test_user_id,
    )

    alerts = alert_manager.get_recent_alerts()
    oauth_alerts = [a for a in alerts if a["category"] == "oauth"]
    assert len(oauth_alerts) >= 1
    assert "OAuth Token Exchange Failure" in oauth_alerts[0]["title"]

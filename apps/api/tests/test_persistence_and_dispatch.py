import pytest
import asyncio
from uuid import uuid4
from fastapi.testclient import TestClient

from app.main import app
from app.agents.orchestration.orchestrator import OrchestratorEngine
from app.agents.orchestration.execution_store import get_execution_store, BranchKind
from app.core.idempotency import check_and_store_idempotency_key
from app.repos.orchestration_repo import OrchestrationRepository

client = TestClient(app)


class TestHealthAndReadyEndpoints:
    def test_health_endpoint(self):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "supabase" in data
        assert "redis" in data

    def test_ready_endpoint(self):
        response = client.get("/ready")
        assert response.status_code in (200, 503, 530)
        data = response.json()
        assert "ready" in data
        assert "supabase" in data
        assert "redis" in data


class TestIdempotencyCheck:
    def test_idempotency_key_deduplication(self):
        key = f"test-key-{uuid4()}"
        endpoint = "/api/v1/agents/execute"

        # First request should succeed
        assert check_and_store_idempotency_key(key, endpoint=endpoint) is True

        # Second request with same key should be blocked as duplicate
        assert check_and_store_idempotency_key(key, endpoint=endpoint) is False


class TestExecutionStoreSupabaseIntegration:
    def test_execution_store_snapshot_and_branch(self):
        store = get_execution_store()

        class DummyRun:
            id = uuid4()
            goal = "Test persistence goal"
            state = "SUCCEEDED"
            context = {"key": "val"}
            final_output = {"result": "success"}
            events = []
            creator_id = uuid4()

            class DummyBus:
                def history(self, limit=500):
                    return []

            class DummyBudget:
                max_revisions = 3
                revisions_used = 1
                max_tool_calls = 10
                tool_calls_used = 2
                max_tokens = 1000
                tokens_used = 150
                max_cost_usd = 1.0
                cost_used = 0.05

            bus = DummyBus()
            budget = DummyBudget()
            thresholds = {}

        snap = store.capture_from_run(DummyRun())
        assert snap is not None
        assert snap.goal == "Test persistence goal"

        fetched = store.get_snapshot(snap.id)
        assert fetched is not None
        assert fetched.id == snap.id

        branch = store.register_branch(
            root_id=snap.workflow_run_id,
            parent_id=None,
            child_id=uuid4(),
            kind=BranchKind.FORK,
            overrides={"custom": "override"},
        )
        assert branch is not None
        assert branch.root_workflow_run_id == snap.workflow_run_id

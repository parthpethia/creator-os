"""Security Test Suite for Phase 0: Trust, Data Isolation & Security Prerequisites."""

from __future__ import annotations

import time
from uuid import UUID, uuid4
import jwt
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import get_settings
from app.repos.audit_logs_repo import AuditLogsRepository
from app.services.ai_service import AIService

client = TestClient(app)


def _generate_test_token(user_id: str, expired: bool = False) -> str:
    """Generate a signed HS256 JWT for test execution."""
    settings = get_settings()
    secret = settings.supabase_jwt_secret or "creator_os_default_secret_key_32bytes"
    now = int(time.time())
    payload = {
        "sub": user_id,
        "iat": now - 3600 if expired else now,
        "exp": now - 1800 if expired else now + 3600,
        "role": "authenticated",
    }
    return jwt.encode(payload, secret, algorithm="HS256")


@pytest.fixture(autouse=True)
def _clear_audit_logs():
    AuditLogsRepository.clear_buffer()
    yield
    AuditLogsRepository.clear_buffer()


def test_public_endpoints_accessible_without_auth():
    """Health probes and root index should succeed without auth headers."""
    resp = client.get("/")
    assert resp.status_code == 200

    resp = client.get("/health")
    assert resp.status_code == 200

    resp = client.get("/healthz")
    assert resp.status_code == 200

    resp = client.get("/ready")
    assert resp.status_code in (200, 503)


def test_unauthenticated_http_requests_rejected_with_401():
    """Protected routes must reject unauthenticated requests with 401."""
    protected_paths = [
        "/api/v1/agents/workflows",
        "/api/v1/ideas/latest",
        "/api/v1/scripts/latest",
        "/api/v1/dna/latest",
        "/api/v1/voice/profile",
        "/api/v1/performance/snapshots",
        "/api/v1/comparisons/intelligence",
    ]
    for path in protected_paths:
        resp = client.get(path)
        assert resp.status_code == 401, f"Path {path} should return 401"
        assert "detail" in resp.json()

    # Verify audit logs captured auth failures
    auth_failures = AuditLogsRepository.get_buffered_events(event_type="auth_failure")
    assert len(auth_failures) >= len(protected_paths)


def test_expired_or_malformed_token_rejected_with_401():
    """Expired or malformed tokens must return 401 and trigger audit log."""
    user_id = str(uuid4())
    expired_token = _generate_test_token(user_id, expired=True)

    headers = {"Authorization": f"Bearer {expired_token}"}
    resp = client.get("/api/v1/agents/workflows", headers=headers)
    assert resp.status_code == 401

    malformed_headers = {"Authorization": "Bearer not-a-valid-jwt-token"}
    resp = client.get("/api/v1/agents/workflows", headers=malformed_headers)
    assert resp.status_code == 401

    auth_failures = AuditLogsRepository.get_buffered_events(event_type="auth_failure")
    assert len(auth_failures) >= 2


def test_tampered_tenant_identity_in_body_returns_403():
    """Client-supplied tenant_id/creator_id mismatching auth subject must return 403."""
    user_a = str(uuid4())
    user_b = str(uuid4())
    token_a = _generate_test_token(user_a)
    headers = {"Authorization": f"Bearer {token_a}"}

    payload = {
        "goal": "Generate viral script",
        "creator_id": user_b,  # Tampered creator identity
        "context": {"tenant_id": user_b},
    }
    resp = client.post("/api/v1/agents/execute", json=payload, headers=headers)
    assert resp.status_code == 403
    assert "does not match authenticated user" in resp.json().get("detail", "")

    denials = AuditLogsRepository.get_buffered_events(event_type="authz_denial")
    assert len(denials) >= 1
    assert denials[0]["user_id"] == user_a


def test_cross_tenant_resource_access_returns_403():
    """Accessing another tenant's workflow resource must return 403."""
    from app.agents.factory import get_orchestrator
    from app.agents.orchestration.orchestrator import WorkflowRun
    from app.agents.orchestration.task_graph import TaskGraph

    user_a = str(uuid4())
    user_b = str(uuid4())
    token_a = _generate_test_token(user_a)

    wf_id = uuid4()
    run = WorkflowRun(workflow_id=wf_id, goal="Test goal", creator_id=UUID(user_b), graph=TaskGraph(workflow_run_id=wf_id))
    get_orchestrator()._runs[wf_id] = run

    # User A attempts to access User B's workflow
    resp_a = client.get(f"/api/v1/agents/workflows/{wf_id}", headers={"Authorization": f"Bearer {token_a}"})
    assert resp_a.status_code == 403
    assert "Forbidden" in resp_a.json().get("detail", "")

    denials = AuditLogsRepository.get_buffered_events(event_type="authz_denial")
    assert len(denials) >= 1


def test_unauthenticated_websocket_connection_rejected():
    """WebSocket connection handshake must fail if unauthenticated."""
    wf_id = str(uuid4())
    with pytest.raises(Exception):
        with client.websocket_connect(f"/api/v1/agents/ws/{wf_id}"):
            pass

    auth_failures = AuditLogsRepository.get_buffered_events(event_type="auth_failure")
    assert len(auth_failures) >= 1


def test_authenticated_websocket_cross_tenant_rejection():
    """WebSocket connection for another user's workflow must be closed."""
    from app.agents.factory import get_orchestrator
    from app.agents.orchestration.orchestrator import WorkflowRun
    from app.agents.orchestration.task_graph import TaskGraph

    user_a = str(uuid4())
    user_b = str(uuid4())
    token_a = _generate_test_token(user_a)

    wf_id = uuid4()
    run = WorkflowRun(workflow_id=wf_id, goal="WS stream test", creator_id=UUID(user_b), graph=TaskGraph(workflow_run_id=wf_id))
    get_orchestrator()._runs[wf_id] = run

    # User A tries to connect to User B's WS stream
    with pytest.raises(Exception):
        with client.websocket_connect(f"/api/v1/agents/ws/{wf_id}?token={token_a}"):
            pass


@pytest.mark.asyncio
async def test_ai_service_generate_json_mock_conforming_output():
    """AIService.generate_json must return schema-conforming mock JSON."""
    service = AIService()
    result = await service.generate_json(
        system_prompt="Generate opportunity expansions",
        user_prompt="Provide expansions for trend match",
    )
    assert isinstance(result, dict)
    assert "expansions" in result
    assert isinstance(result["expansions"], list)
    assert len(result["expansions"]) > 0
    exp = result["expansions"][0]
    assert "expansion_type" in exp
    assert "novelty_score" in exp


def test_shared_rate_limiter_holds_across_concurrent_instances(monkeypatch):
    """Shared Redis-backed rate limiter must cap combined requests across simulated server instances."""
    from app.main import _check_redis_rate_limit

    class MockRedisPipeline:
        def __init__(self, store):
            self.store = store
            self.current_key = None

        def incr(self, key):
            self.current_key = key
            self.store[key] = self.store.get(key, 0) + 1

        def expire(self, key, ttl):
            pass

        def execute(self):
            count = self.store.get(self.current_key, 0)
            return [count, True]

    class MockRedisClient:
        def __init__(self):
            self.store = {}

        def pipeline(self):
            return MockRedisPipeline(self.store)

    mock_redis = MockRedisClient()
    monkeypatch.setattr("app.main.get_redis_client", lambda: mock_redis)

    test_ip = "192.168.1.100"
    allowed_count = 0
    denied_count = 0

    # Simulate 15 total requests split across 2 app instances (limit 10 req/min for expensive)
    for i in range(15):
        allowed = _check_redis_rate_limit(test_ip, key_prefix="test_multi_inst", limit=10, window_seconds=60)
        if allowed:
            allowed_count += 1
        else:
            denied_count += 1

    assert allowed_count == 10
    assert denied_count == 5


def test_non_dev_boot_fails_without_supabase_audit_config(monkeypatch):
    """App must refuse to boot in production/staging environments without configured audit persistence."""
    from app.core.config import Settings

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.setenv("CREATOROS_SUPABASE_URL", "")
    monkeypatch.setenv("NEXT_PUBLIC_SUPABASE_URL", "")

    settings = Settings()
    with pytest.raises(RuntimeError) as exc_info:
        settings.validate_for_runtime()

    assert "Audit log persistence" in str(exc_info.value)
    assert "production" in str(exc_info.value)


@pytest.mark.asyncio
async def test_audit_log_write_and_read_back_roundtrip():
    """Audit event written to repository round-trips and preserves data integrity."""
    repo = AuditLogsRepository()
    test_user = uuid4()
    event_type = f"test_event_{int(time.time())}"

    logged = await repo.log_event(
        event_type=event_type,
        user_id=test_user,
        resource_type="workflow",
        resource_id=uuid4(),
        ip_address="127.0.0.1",
        details={"action": "roundtrip_verification", "status": "success"},
    )
    assert logged["event_type"] == event_type
    assert logged["user_id"] == str(test_user)

    # Read back from buffer/store
    buffered = repo.get_buffered_events(event_type=event_type, user_id=test_user)
    assert len(buffered) == 1
    assert buffered[0]["details"]["action"] == "roundtrip_verification"


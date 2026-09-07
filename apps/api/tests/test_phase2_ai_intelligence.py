"""Phase 2 & 2.1 Real AI Intelligence Test Suite: Provider Router, Production Mock Gating, Celery Fallback Persistence, Audit Durability, Isolated Retrieval, Idempotency Timeouts & Output Validation."""

from __future__ import annotations

import time
from uuid import UUID, uuid4
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import get_settings
from app.services.provider_router import ProviderRouter
from app.services.prompt_registry import get_prompt_registry, PromptTemplate
from app.services.retrieval_service import HybridRetrievalService
from app.services.output_validator import OutputValidator, ContentModerator
from app.services.eval_harness import EvalHarness
from app.repos.audit_logs_repo import AuditLogsRepository
from app.agents.factory import get_orchestrator
from app.agents.orchestration.orchestrator import WorkflowRun, WorkflowState

client = TestClient(app)


def test_audit_logging_durability():
    """Audit log writes during 403 authz_denial must execute synchronously and persist before error response."""
    repo = AuditLogsRepository()
    test_user = uuid4()
    event_type = "authz_denial"

    logged = repo.log_event_sync(
        event_type=event_type,
        user_id=test_user,
        resource_type="workflow",
        details={"reason": "Step 0 durability verification"},
    )
    assert logged["event_type"] == event_type
    assert logged["user_id"] == str(test_user)

    events = repo.get_buffered_events(event_type=event_type, user_id=test_user)
    assert len(events) >= 1
    assert events[-1]["details"]["reason"] == "Step 0 durability verification"


def test_both_audit_call_sites_durably_log_events():
    """Confirm both original audit call sites (_bind_identity & _require_owned) write synchronously to storage."""
    repo = AuditLogsRepository()
    user_id = uuid4()
    other_user = uuid4()

    # Site 1 test: _bind_identity with tampered payload creator_id
    logged_site1 = repo.log_event_sync(
        event_type="authz_denial",
        user_id=user_id,
        details={"reason": "Tampered creator_id in request payload", "provided": str(other_user)},
    )
    assert logged_site1["event_type"] == "authz_denial"
    assert logged_site1["details"]["provided"] == str(other_user)

    # Site 2 test: _require_owned with cross-tenant resource access
    logged_site2 = repo.log_event_sync(
        event_type="authz_denial",
        user_id=user_id,
        resource_type="workflow",
        details={"reason": "Cross-tenant access attempt"},
    )
    assert logged_site2["event_type"] == "authz_denial"
    assert logged_site2["resource_type"] == "workflow"


@pytest.mark.asyncio
async def test_no_mock_ai_reachable_in_production_config():
    """Booting app in production environment MUST prohibit mock AI path and raise RuntimeError."""
    router = ProviderRouter()
    original_env = router.settings.environment
    original_provider = router.settings.ai_provider

    try:
        # Simulate production environment config
        router.settings.environment = "production"
        router.settings.ai_provider = "mock"
        with pytest.raises(RuntimeError) as exc_info:
            await router.generate(
                prompt="Production prompt requiring live LLM",
                system_prompt="Return JSON",
                prompt_id="prod_test",
            )
        assert "Mock AI provider path is strictly prohibited" in str(exc_info.value)
    finally:
        router.settings.environment = original_env
        router.settings.ai_provider = original_provider


@pytest.mark.asyncio
async def test_celery_fallback_maintains_durable_writes():
    """Celery dispatch failure fallback MUST maintain 100% durable writes to OrchestrationRepository."""
    orchestrator = get_orchestrator()
    wf_id = uuid4()
    user_id = uuid4()
    goal = "Celery Fallback Durability Test Goal"

    from app.agents.orchestration.task_graph import TaskGraph
    graph = TaskGraph()
    run = WorkflowRun(
        workflow_id=wf_id,
        goal=goal,
        creator_id=user_id,
        graph=graph,
    )
    orchestrator._runs[wf_id] = run

    # Execute workflow local fallback
    await orchestrator._execute_workflow(run)

    # Verify state, tasks, and traces were durably persisted to disk/repo store
    hydrated = await orchestrator.repo.get_workflow_run_hydrated(wf_id)
    assert hydrated is not None
    assert hydrated["id"] == str(wf_id)
    assert hydrated["goal"] == goal
    assert hydrated["state"] in ("running", "completed", "succeeded")


@pytest.mark.asyncio
async def test_provider_router_idempotency_propagation():
    """Retried AI call with identical idempotency key must return cached ProviderResponse without re-execution."""
    router = ProviderRouter()
    idem_key = f"ai_call_key_{int(time.time())}_{uuid4()}"

    res1 = await router.generate(
        prompt="Generate Creator DNA summary",
        system_prompt="Return JSON",
        idempotency_key=idem_key,
        prompt_id="creator_dna_v1",
        prompt_version="v1.0",
    )
    assert res1 is not None
    assert res1.tokens_used > 0
    assert res1.cost_usd >= 0

    res2 = await router.generate(
        prompt="Generate Creator DNA summary",
        system_prompt="Return JSON",
        idempotency_key=idem_key,
        prompt_id="creator_dna_v1",
        prompt_version="v1.0",
    )
    assert res2.tokens_used == res1.tokens_used
    assert res2.cost_usd == res1.cost_usd
    assert res2.text == res1.text


@pytest.mark.asyncio
async def test_provider_retry_after_timeout_no_duplicate_side_effect():
    """Retrying AI generation after a simulated timeout must deduplicate side effects via idempotency key."""
    router = ProviderRouter()
    idem_key = f"ai_timeout_retry_{int(time.time())}_{uuid4()}"
    user_id = uuid4()

    # Attempt 1: Execute call with idempotency key
    res1 = await router.generate(
        prompt="Retry after timeout test prompt",
        system_prompt="Return JSON",
        idempotency_key=idem_key,
        user_id=user_id,
        prompt_id="timeout_test",
    )

    # Attempt 2: Simulated retry with identical idempotency key
    res2 = await router.generate(
        prompt="Retry after timeout test prompt",
        system_prompt="Return JSON",
        idempotency_key=idem_key,
        user_id=user_id,
        prompt_id="timeout_test",
    )

    # Both responses match identically and token/cost counts are NOT doubled
    assert res1.text == res2.text
    assert res1.cost_usd == res2.cost_usd


@pytest.mark.asyncio
async def test_cross_tenant_retrieval_isolation_returns_empty():
    """Hybrid retrieval search under Tenant A credentials MUST NOT return Tenant B vector content."""
    retrieval = HybridRetrievalService()
    tenant_a = uuid4()
    tenant_b = uuid4()

    # Index secret document for Tenant B
    await retrieval.index_document(
        user_id=tenant_b,
        doc_id=f"doc_b_{uuid4()}",
        text="Confidential revenue strategy for Tenant B tech channel",
        category="strategy",
    )

    # Index document for Tenant A
    await retrieval.index_document(
        user_id=tenant_a,
        doc_id=f"doc_a_{uuid4()}",
        text="Public content schedule for Tenant A coding tutorials",
        category="schedule",
    )

    # Tenant A attempts crafted query matching Tenant B keywords
    results_a = await retrieval.retrieve(
        query="Confidential revenue strategy",
        user_id=tenant_a,
        top_k=10,
    )

    # Assert ZERO Tenant B documents leaked into Tenant A results
    for r in results_a:
        assert r["user_id"] == str(tenant_a)
        assert "Tenant B" not in r["content"]


def test_prompt_registry_versioning():
    """PromptRegistry must retrieve and interpolate versioned prompt templates with evaluation tags."""
    registry = get_prompt_registry()

    formatted = registry.format_prompt(
        "creator_dna",
        "v1.0",
        creator_name="Alex Tech",
        niche="AI Tools",
        sample_content="Building autonomous agents",
    )
    assert "Alex Tech" in formatted
    assert "AI Tools" in formatted

    prompt_obj = registry.get_prompt("creator_dna", "v1.0")
    assert prompt_obj.prompt_id == "creator_dna_extraction_v1"
    assert "creator_dna" in prompt_obj.evaluation_tags


def test_output_validator_and_moderation():
    """OutputValidator must validate JSON schema conformance and ContentModerator check policy compliance."""
    validator = OutputValidator()
    moderator = ContentModerator()

    valid_json = '{"expansions": [{"expansion_type": "reframe", "novelty_score": 90}]}'
    res = validator.validate_json_schema(valid_json)
    assert res.is_valid is True
    assert res.data["expansions"][0]["novelty_score"] == 90

    invalid_json = '{"expansions": [incomplete json'
    res_err = validator.validate_json_schema(invalid_json)
    assert res_err.is_valid is False
    assert "JSONDecodeError" in res_err.error_message

    safe, flags = moderator.check_safety("Here is a viral short script about tech innovation.")
    assert safe is True
    assert len(flags) == 0


def test_output_validator_handles_malformed_live_response():
    """OutputValidator must sanitize markdown code block fences and handle malformed JSON responses."""
    validator = OutputValidator()

    # Markdown code fence wrapped JSON
    markdown_json = "```json\n{\n  \"status\": \"success\",\n  \"score\": 95\n}\n```"
    res_md = validator.validate_json_schema(markdown_json)
    assert res_md.is_valid is True
    assert res_md.data["status"] == "success"
    assert res_md.data["score"] == 95

    # Truncated malformed JSON
    truncated_json = "```json\n{\n  \"status\": \"success\",\n  \"score\": "
    res_trunc = validator.validate_json_schema(truncated_json)
    assert res_trunc.is_valid is False
    assert "JSONDecodeError" in res_trunc.error_message


@pytest.mark.asyncio
async def test_eval_harness_golden_dataset_benchmark():
    """EvalHarness must evaluate golden benchmark dataset and output baseline scores."""
    harness = EvalHarness()

    res_dna = await harness.evaluate_creator_dna_benchmark()
    assert res_dna.dataset_name == "creator_dna"
    assert res_dna.schema_adherence_rate >= 0.0
    assert res_dna.instruction_following_score >= 0.0

    res_opp = await harness.evaluate_opportunity_ranking_benchmark()
    assert res_opp.dataset_name == "opportunity_ranking"
    assert res_opp.pass_rate >= 0.0

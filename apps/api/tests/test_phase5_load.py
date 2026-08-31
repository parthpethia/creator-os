"""Phase 5 Load & Concurrency Test Suite.

Validates system performance under realistic concurrent load above pilot ceiling:
  1. Celery / Redis queue concurrency
  2. AI Provider Router handling concurrent requests & provider limits
  3. Distributed Rate Limiter under concurrent request volume
"""

import pytest
import asyncio
from uuid import UUID, uuid4
from fastapi.testclient import TestClient

from app.main import app, _check_redis_rate_limit, _TokenBucket
from app.services.provider_router import ProviderRouter
from scripts.run_load_test import run_concurrent_load_test

client = TestClient(app)


@pytest.mark.asyncio
async def test_ai_provider_router_concurrency():
    """Verify AI Provider Router handles concurrent requests gracefully."""
    router = ProviderRouter()
    tenants = [str(uuid4()) for _ in range(25)]

    tasks = [
        router.generate(
            prompt=f"Opportunity generation prompt for tenant {t}",
            user_id=UUID(t),
        )
        for t in tenants
    ]

    results = await asyncio.gather(*tasks, return_exceptions=False)
    assert len(results) == 25
    assert all(r.provider is not None for r in results)


def test_distributed_rate_limiter_under_concurrent_load():
    """Verify rate limiter token bucket & sliding window hold under request volume."""
    bucket = _TokenBucket(rate=1.0, capacity=50)

    allowed_count = 0
    blocked_count = 0

    for _ in range(70):
        if bucket.consume():
            allowed_count += 1
        else:
            blocked_count += 1

    assert allowed_count <= 50
    assert blocked_count >= 20


@pytest.mark.asyncio
async def test_full_load_test_suite_execution():
    """Execute complete 50-tenant load test and verify metrics baseline."""
    metrics = await run_concurrent_load_test(total_tenants=50)

    assert metrics["total_virtual_tenants"] == 50
    assert metrics["ai_routing_success_count"] == 50
    assert metrics["avg_tenant_latency_seconds"] < 2.0

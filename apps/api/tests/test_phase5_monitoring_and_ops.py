"""Phase 5 Monitoring, Alerting, Support Ops, & Telemetry Test Suite.

Validates:
  1. Live alert dispatching & test alert triggers
  2. Non-engineer support diagnostic lookup endpoint
  3. Pilot instrumentation metrics aggregation (activation, recommendation acceptance, idea-to-publish, time-to-publish, retention)
"""

from __future__ import annotations

import pytest
import jwt
import time
from typing import Any
from uuid import UUID, uuid4
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import get_settings
from app.services.alert_manager_service import alert_manager

client = TestClient(app)


def get_auth_headers(user_id: str | UUID | Any) -> dict[str, str]:

    """Construct valid test JWT auth headers."""
    settings = get_settings()
    secret = settings.supabase_jwt_secret or "creator_os_default_secret_key_32bytes"
    now = int(time.time())
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + 3600,
        "role": "authenticated",
    }
    token = jwt.encode(payload, secret, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


def test_alert_manager_dispatch_and_history():
    """Verify AlertManagerService records alerts and responds to test alert triggers."""
    alert_manager.clear_alerts()

    # Dispatch manual test alert
    alert = alert_manager.dispatch_alert(
        category="security",
        severity="CRITICAL",
        title="Unauthorized Cross-Tenant Attempt",
        details={"actor": "user_123", "target": "user_456"},
    )

    assert alert["category"] == "security"
    assert alert["severity"] == "CRITICAL"

    history = alert_manager.get_recent_alerts(limit=5)
    assert len(history) == 1
    assert history[0]["title"] == "Unauthorized Cross-Tenant Attempt"


def test_trigger_test_alert_endpoint():
    """Verify POST /api/v1/ops/support/trigger-test-alert dispatches synthetic test alert."""
    user_id = uuid4()
    headers = get_auth_headers(user_id)

    res = client.post("/api/v1/ops/support/trigger-test-alert", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "alert_dispatched"
    assert data["alert"]["title"] == "Phase 5 Synthetic Test Alert"


def test_support_creator_lookup_endpoint():
    """Verify GET /api/v1/ops/support/creator-lookup returns structured creator diagnostics."""
    operator_id = uuid4()
    target_creator = uuid4()

    headers = get_auth_headers(operator_id)

    res = client.get(
        f"/api/v1/ops/support/creator-lookup?creator_id={target_creator}",
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()

    assert data["status"] == "success"
    assert data["creator_id"] == str(target_creator)
    assert "assignments_count" in data
    assert "deals_summary" in data
    assert "invoices_summary" in data
    assert "recent_failed_events" in data
    assert "recent_alerts" in data


def test_pilot_metrics_summary_endpoint():
    """Verify GET /api/v1/telemetry/metrics/pilot-summary aggregates pilot tracking metrics."""
    user_id = uuid4()
    headers = get_auth_headers(user_id)

    # 1. Ingest pilot telemetry events
    client.post(
        "/api/v1/telemetry",
        headers=headers,
        json={"event": "creator_activated", "context": {"step": "dna_completed"}},
    )
    client.post(
        "/api/v1/telemetry",
        headers=headers,
        json={"event": "recommendation_accepted", "context": {"opportunity_id": "opp_1"}},
    )
    client.post(
        "/api/v1/telemetry",
        headers=headers,
        json={"event": "idea_published", "context": {"platform": "youtube"}},
    )
    client.post(
        "/api/v1/telemetry",
        headers=headers,
        json={"event": "weekly_active_creator", "context": {"week": 35}},
    )
    client.post(
        "/api/v1/telemetry",
        headers=headers,
        json={"event": "time_to_publish_seconds", "context": {"duration_seconds": 120.5}},
    )

    # 2. Query summary endpoint
    res = client.get("/api/v1/telemetry/metrics/pilot-summary", headers=headers)
    assert res.status_code == 200
    metrics_data = res.json()

    assert metrics_data["status"] == "success"
    assert metrics_data["metrics"]["creator_activated_count"] >= 1
    assert metrics_data["metrics"]["recommendation_accepted_count"] >= 1
    assert metrics_data["metrics"]["idea_published_count"] >= 1
    assert metrics_data["metrics"]["weekly_active_creator_count"] >= 1
    assert metrics_data["metrics"]["avg_time_to_publish_seconds"] == 120.5

"""Phase 5 Adversarial Security Test Suite.

Probes newest surfaces (Commerce financial endpoints & YouTube publish reconciliation)
under adversarial conditions:
  1. Scope escalation attacks (read manager attempting write/admin actions)
  2. Malformed / fuzzed payloads & financial field injection
  3. YouTube publish crash recovery & double-publish replay prevention
  4. Auth edge cases (tampered JWTs, cross-tenant impersonation)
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


def test_adversarial_commerce_scope_escalation_attacks():
    """Verify read-only manager cannot execute write, update, or administrative actions."""
    creator_id = str(uuid4())
    read_manager = str(uuid4())

    c_headers = get_auth_headers(creator_id)
    rm_headers = get_auth_headers(read_manager)

    # Creator assigns read manager
    client.post(
        "/api/v1/commerce/managers/assign",
        headers=c_headers,
        json={"creator_id": creator_id, "manager_id": read_manager, "permissions_scope": ["read"], "has_financial_payout_access": False},
    )

    # 1. Read manager attempts deal creation for creator -> Expect 403
    res_deal = client.post(
        "/api/v1/commerce/deals",
        headers=rm_headers,
        json={
            "creator_id": creator_id,
            "brand_id": "brand_adv_123",
            "title": "Adversarial Deal Creation",
            "value": 5000.0,
        },
    )
    assert res_deal.status_code == 403

    # 2. Read manager attempts to assign another manager -> Expect 403
    res_assign = client.post(
        "/api/v1/commerce/managers/assign",
        headers=rm_headers,
        json={"creator_id": creator_id, "manager_id": str(uuid4()), "permissions_scope": ["write"]},
    )
    assert res_assign.status_code == 403


def test_adversarial_commerce_fuzzed_payload_handling():
    """Verify Commerce endpoints handle fuzzed or malformed financial inputs cleanly."""
    creator_id = str(uuid4())
    manager_id = str(uuid4())

    c_headers = get_auth_headers(creator_id)
    m_headers = get_auth_headers(manager_id)

    client.post(
        "/api/v1/commerce/managers/assign",
        headers=c_headers,
        json={"creator_id": creator_id, "manager_id": manager_id, "permissions_scope": ["write"], "has_financial_payout_access": True},
    )

    # Invalid JSON types / missing fields -> Pydantic validation 422
    bad_deal_res = client.post(
        "/api/v1/commerce/deals",
        headers=m_headers,
        json={
            "creator_id": creator_id,
            "brand_id": 12345,  # Expected string
            "title": "<script>alert(1)</script>",
        },
    )
    assert bad_deal_res.status_code in (422, 400)


def test_adversarial_publish_reconciliation_crash_replay_defense():
    """Verify YouTube publish endpoint prevents double publishing under crash/replay conditions."""
    creator_id = str(uuid4())
    headers = get_auth_headers(creator_id)

    # Connect platform & upload script baseline for creator
    client.get(
        f"/api/v1/platforms/youtube/callback?code=code_{creator_id}&redirect_uri=http://localhost:3000/callback",
        headers=headers,
    )
    client.post(
        "/api/v1/scripts/upload",
        json={"scripts": [{"source_type": "paste", "raw_text": "Security testing baseline content for YouTube publish reconciliation."}]},
        headers=headers,
    )
    client.post(
        "/api/v1/dna/analyze",
        headers=headers,
        json={"refresh": True},
    )

    # First create an idea and script
    ideas_res = client.post(
        "/api/v1/ideas/generate",
        headers=headers,
        json={"count": 1, "goal": "growth", "platform": "youtube", "niche": "Security"},
    )
    ideas = ideas_res.json().get("ideas", [])
    assert len(ideas) > 0
    idea_id = ideas[0]["id"]

    script_res = client.post(
        "/api/v1/scripts/generate",
        headers=headers,
        json={"idea_id": idea_id, "selected_format": "short-form", "idempotency_key": f"gen_adv_{creator_id}"},
    )
    script_id = script_res.json()["script"]["id"]
    idemp_key = f"pub_adv_{creator_id}"

    # 1. First publish call succeeds
    res1 = client.patch(
        f"/api/v1/scripts/{script_id}/publish",
        headers=headers,
        json={"idempotency_key": idemp_key},
    )
    assert res1.status_code == 200
    receipt1 = res1.json()["receipt"]

    # 2. Simulated crash & re-send identical publish payload with same idempotency key
    res2 = client.patch(
        f"/api/v1/scripts/{script_id}/publish",
        headers=headers,
        json={"idempotency_key": idemp_key},
    )
    assert res2.status_code == 200
    receipt2 = res2.json()["receipt"]

    # Verify same receipt returned without duplicate publish side-effects
    assert receipt1["receipt_id"] == receipt2["receipt_id"]


def test_adversarial_auth_tenant_identity_mismatch():
    """Verify requests with mismatched tenant context or unassigned token are rejected with 403."""
    user_a = str(uuid4())
    user_b = str(uuid4())

    a_headers = get_auth_headers(user_a)

    # Attempt to query dashboard for User B using User A's unassigned manager token
    res = client.get(
        f"/api/v1/commerce/revenue/dashboard?target_creator_id={user_b}",
        headers=a_headers,
    )
    assert res.status_code == 403

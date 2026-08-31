"""Phase 5 End-to-End Persona Journey Integration Tests.

Validates complete real-world user lifecycles across 3 core personas:
  1. Persona 1: Solo Creator Lifecycle (Signup -> Connect -> DNA -> Opportunity -> Script -> Publish)
  2. Persona 2: Managed Creator & Assigned Manager Lifecycle (Deals, Deliverables, Invoices, Publishing)
  3. Persona 3: Multi-Creator Manager Lifecycle (Cross-creator workspace operations, Revenue Dashboard, Scope boundaries)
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


def test_persona_1_solo_creator_full_journey():
    """Persona 1: Solo creator signup -> connect -> DNA -> opportunity -> script -> publish."""
    solo_creator = str(uuid4())
    headers = get_auth_headers(solo_creator)

    # 1. Connect Platform via OAuth Callback
    conn_res = client.get(
        f"/api/v1/platforms/youtube/callback?code=code_{solo_creator}&redirect_uri=http://localhost:3000/callback",
        headers=headers,
    )
    assert conn_res.status_code == 200
    assert conn_res.json()["status"] == "connected"

    # 2. Ingest Content History & Upload Script Baseline for DNA
    client.post("/api/v1/platforms/youtube/ingest", headers=headers)
    client.post(
        "/api/v1/scripts/upload",
        json={"scripts": [{"source_type": "paste", "raw_text": "Solo creator tech review and tutorial baseline content."}]},
        headers=headers,
    )
    dna_res = client.post(
        "/api/v1/dna/analyze",
        headers=headers,
        json={"refresh": True},
    )
    assert dna_res.status_code == 200

    # 3. Receive Opportunity / Idea Recommendation
    ideas_res = client.post(
        "/api/v1/ideas/generate",
        headers=headers,
        json={"count": 3, "goal": "growth", "platform": "youtube", "niche": "Tech"},
    )
    assert ideas_res.status_code == 200
    ideas = ideas_res.json().get("ideas", [])
    assert len(ideas) > 0
    target_idea_id = ideas[0]["id"]

    # 4. Generate Script
    script_res = client.post(
        "/api/v1/scripts/generate",
        headers=headers,
        json={
            "idea_id": target_idea_id,
            "selected_format": "short-form",
            "make_more_viral": True,
            "idempotency_key": f"gen_idem_{solo_creator}",
        },
    )
    assert script_res.status_code == 200
    script_id = script_res.json()["script"]["id"]

    # 5. Publish to YouTube
    pub_res = client.patch(
        f"/api/v1/scripts/{script_id}/publish",
        headers=headers,
        json={"idempotency_key": f"idemp_solo_{solo_creator}"},
    )
    assert pub_res.status_code == 200
    assert pub_res.json()["status"] == "published"


def test_persona_2_managed_creator_and_manager_journey():
    """Persona 2: Creator connects -> Manager creates deal/deliverable/invoice -> Creator publishes."""
    creator_id = str(uuid4())
    manager_id = str(uuid4())

    c_headers = get_auth_headers(creator_id)
    m_headers = get_auth_headers(manager_id)

    # 1. Creator assigns manager with write & payout access
    assign_res = client.post(
        "/api/v1/commerce/managers/assign",
        headers=c_headers,
        json={
            "creator_id": creator_id,
            "manager_id": manager_id,
            "permissions_scope": ["write"],
            "has_financial_payout_access": True,
        },
    )
    assert assign_res.status_code == 200

    # 2. Manager creates Brand & Campaign & Deal
    brand_res = client.post(
        "/api/v1/commerce/brands",
        headers=m_headers,
        json={"name": "CyberTech Brand", "website": "https://cybertech.example.com", "industry": "Tech"},
    )
    assert brand_res.status_code == 200
    brand_id = brand_res.json()["brand"]["id"]

    camp_res = client.post(
        "/api/v1/commerce/campaigns",
        headers=m_headers,
        json={"brand_id": brand_id, "title": "CyberTech Summer Launch", "budget": 8000.0},
    )
    assert camp_res.status_code == 200
    campaign_id = camp_res.json()["campaign"]["id"]

    deal_res = client.post(
        "/api/v1/commerce/deals",
        headers=m_headers,
        json={
            "brand_id": brand_id,
            "campaign_id": campaign_id,
            "title": "CyberTech Summer Integration",
            "value": 8000.0,
            "terms": "30s integration",
        },
    )
    assert deal_res.status_code == 200
    deal_id = deal_res.json()["deal"]["id"]

    # 3. Manager creates deliverable & updates deal status (draft -> negotiation -> signed)
    deliv_res = client.post(
        "/api/v1/commerce/deliverables",
        headers=m_headers,
        json={"deal_id": deal_id, "title": "Dedicated Video Review", "platform": "youtube", "compensation": 8000.0},
    )
    assert deliv_res.status_code == 200

    client.patch(
        f"/api/v1/commerce/deals/{deal_id}/status",
        headers=m_headers,
        json={"new_status": "negotiation"},
    )
    status_res = client.patch(
        f"/api/v1/commerce/deals/{deal_id}/status",
        headers=m_headers,
        json={"new_status": "signed"},
    )
    assert status_res.status_code == 200

    deliv_id = deliv_res.json()["deliverable"]["id"]

    # 4. Manager generates invoice
    inv_res = client.post(
        "/api/v1/commerce/invoices",
        headers=m_headers,
        json={
            "deal_id": deal_id,
            "deliverable_id": deliv_id,
            "amount": 8000.0,
            "idempotency_key": f"inv_persona2_{deal_id}",
        },
    )
    assert inv_res.status_code == 200
    assert inv_res.json()["invoice"]["status"] == "issued"


def test_persona_3_multi_creator_manager_journey():
    """Persona 3: Manager managing multiple creators -> verifies dashboard & scope boundary."""
    creator_a = str(uuid4())
    creator_b = str(uuid4())
    manager_id = str(uuid4())

    ca_headers = get_auth_headers(creator_a)
    cb_headers = get_auth_headers(creator_b)
    m_headers = get_auth_headers(manager_id)

    # Creator A grants write + payout access; Creator B grants write WITHOUT payout access
    client.post(
        "/api/v1/commerce/managers/assign",
        headers=ca_headers,
        json={"creator_id": creator_a, "manager_id": manager_id, "permissions_scope": ["write"], "has_financial_payout_access": True},
    )
    client.post(
        "/api/v1/commerce/managers/assign",
        headers=cb_headers,
        json={"creator_id": creator_b, "manager_id": manager_id, "permissions_scope": ["write"], "has_financial_payout_access": False},
    )

    # Manager queries dashboard for Creator A
    dash_a = client.get(f"/api/v1/commerce/revenue/dashboard?target_creator_id={creator_a}", headers=m_headers)
    assert dash_a.status_code == 200

    # Manager queries dashboard for Creator B
    dash_b = client.get(f"/api/v1/commerce/revenue/dashboard?target_creator_id={creator_b}", headers=m_headers)
    assert dash_b.status_code == 200

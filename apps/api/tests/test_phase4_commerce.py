"""Phase 4 Integration Test Suite — Commerce Domain & Financial Scoping.

Verifies end-to-end sponsored content workflow, manager-creator assignment scoping,
field-level financial permission restriction (payout/bank data gating), revenue dashboard
cross-tenant isolation, deal state machine audit trails, and invoice idempotency.
"""

from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app
from app.repos.audit_logs_repo import AuditLogsRepository
from app.services.financial_permission_service import REDACTED_PAYOUT_FIELD


@pytest.fixture
def client():
    return TestClient(app)


def auth_headers(user_id: str) -> dict[str, str]:
    """Construct test auth headers with bearer token."""
    import jwt
    import time
    from app.core.config import get_settings
    settings = get_settings()
    secret = settings.supabase_jwt_secret or "creator_os_default_secret_key_32bytes"
    now = int(time.time())
    payload = {
        "sub": user_id,
        "iat": now,
        "exp": now + 3600,
        "role": "authenticated",
    }
    token = jwt.encode(payload, secret, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}



@pytest.mark.asyncio
async def test_full_sponsored_content_workflow(client: TestClient):
    """End-to-End Sponsored Content Workflow:
    Brand created -> Campaign created -> Deal signed -> Deliverable completed -> Invoice issued -> Revenue dashboard updated.
    """
    creator_id = str(uuid4())
    headers = auth_headers(creator_id)

    # 1. Create Brand
    brand_resp = client.post(
        "/api/v1/commerce/brands",
        json={"name": "Acme Tech Inc", "website": "https://acme.tech", "industry": "Consumer Tech"},
        headers=headers,
    )
    assert brand_resp.status_code == 200
    brand_id = brand_resp.json()["brand"]["id"]

    # 2. Create Campaign
    camp_resp = client.post(
        "/api/v1/commerce/campaigns",
        json={"brand_id": brand_id, "title": "Q3 Creator Sponsorship", "budget": 10000.0},
        headers=headers,
    )
    assert camp_resp.status_code == 200
    campaign_id = camp_resp.json()["campaign"]["id"]

    # 3. Create Deal
    deal_resp = client.post(
        "/api/v1/commerce/deals",
        json={
            "brand_id": brand_id,
            "campaign_id": campaign_id,
            "title": "Dedicated Video Review",
            "value": 5000.0,
            "terms": "Exclusive 30s integration",
        },
        headers=headers,
    )
    assert deal_resp.status_code == 200
    deal = deal_resp.json()["deal"]
    deal_id = deal["id"]
    assert deal["status"] == "draft"

    # 4. Progress Deal State Machine: draft -> negotiation -> signed
    client.patch(f"/api/v1/commerce/deals/{deal_id}/status", json={"new_status": "negotiation"}, headers=headers)
    signed_resp = client.patch(f"/api/v1/commerce/deals/{deal_id}/status", json={"new_status": "signed"}, headers=headers)
    assert signed_resp.status_code == 200
    assert signed_resp.json()["deal"]["status"] == "signed"

    # 5. Create Deliverable
    deliv_resp = client.post(
        "/api/v1/commerce/deliverables",
        json={"deal_id": deal_id, "title": "YouTube Integration Video", "platform": "youtube", "compensation": 5000.0},
        headers=headers,
    )
    assert deliv_resp.status_code == 200
    deliverable_id = deliv_resp.json()["deliverable"]["id"]

    # 6. Generate Invoice
    inv_resp = client.post(
        "/api/v1/commerce/invoices",
        json={"deal_id": deal_id, "deliverable_id": deliverable_id, "amount": 5000.0, "currency": "USD"},
        headers=headers,
    )
    assert inv_resp.status_code == 200
    invoice = inv_resp.json()["invoice"]
    assert invoice["status"] == "issued"
    assert invoice["amount"] == 5000.0

    # 7. Verify Revenue Dashboard reflects campaign & deal values
    dash_resp = client.get("/api/v1/commerce/revenue/dashboard", headers=headers)
    assert dash_resp.status_code == 200
    dash = dash_resp.json()["dashboard"]
    assert dash["total_gross_deal_value"] == 5000.0
    assert dash["total_invoiced_amount"] == 5000.0
    assert dash["deals_count"] == 1


@pytest.mark.asyncio
async def test_manager_assignment_scoping(client: TestClient):
    """Verify manager access is strictly scoped to assigned creators; unassigned managers are rejected with 403."""
    creator_id = str(uuid4())
    assigned_manager_id = str(uuid4())
    unassigned_manager_id = str(uuid4())

    c_headers = auth_headers(creator_id)
    m1_headers = auth_headers(assigned_manager_id)
    m2_headers = auth_headers(unassigned_manager_id)

    # 1. Creator assigns Manager 1
    assign_resp = client.post(
        "/api/v1/commerce/managers/assign",
        json={"creator_id": creator_id, "manager_id": assigned_manager_id, "has_financial_payout_access": False},
        headers=c_headers,
    )
    assert assign_resp.status_code == 200

    # 2. Creator creates a Brand & Deal
    brand_id = client.post("/api/v1/commerce/brands", json={"name": "Brand Alpha"}, headers=c_headers).json()["brand"]["id"]
    deal_id = client.post(
        "/api/v1/commerce/deals",
        json={"brand_id": brand_id, "title": "Alpha Campaign", "value": 3000.0},
        headers=c_headers,
    ).json()["deal"]["id"]

    # 3. Assigned Manager M1 can access deal & revenue dashboard
    m1_deal_resp = client.get(f"/api/v1/commerce/deals/{deal_id}", headers=m1_headers)
    assert m1_deal_resp.status_code == 200

    m1_dash_resp = client.get(f"/api/v1/commerce/revenue/dashboard?target_creator_id={creator_id}", headers=m1_headers)
    assert m1_dash_resp.status_code == 200

    # 4. Unassigned Manager M2 is rejected with 403 Forbidden
    m2_deal_resp = client.get(f"/api/v1/commerce/deals/{deal_id}", headers=m2_headers)
    assert m2_deal_resp.status_code == 403

    m2_dash_resp = client.get(f"/api/v1/commerce/revenue/dashboard?target_creator_id={creator_id}", headers=m2_headers)
    assert m2_dash_resp.status_code == 403


@pytest.mark.asyncio
async def test_field_level_financial_permission_scoping(client: TestClient):
    """Verify field-level financial permission restriction:
    A manager with deal-visibility but without explicit payout permission can see deal terms but has bank/tax details redacted.
    """
    creator_id = str(uuid4())
    manager_read_id = str(uuid4())
    manager_payout_id = str(uuid4())

    c_headers = auth_headers(creator_id)
    m_read_headers = auth_headers(manager_read_id)
    m_payout_headers = auth_headers(manager_payout_id)

    # 1. Creator sets sensitive payout details
    client.post(
        "/api/v1/commerce/payout-details",
        json={
            "payout_account_number": "ACCT-987654321",
            "bank_routing_number": "ROUT-123456789",
            "tax_id": "TAX-55-999000",
        },
        headers=c_headers,
    )

    # 2. Creator assigns Manager 1 (read deals, but NO payout access)
    client.post(
        "/api/v1/commerce/managers/assign",
        json={"creator_id": creator_id, "manager_id": manager_read_id, "has_financial_payout_access": False},
        headers=c_headers,
    )

    # 3. Creator assigns Manager 2 (WITH payout access)
    client.post(
        "/api/v1/commerce/managers/assign",
        json={"creator_id": creator_id, "manager_id": manager_payout_id, "has_financial_payout_access": True},
        headers=c_headers,
    )

    # 4. Manager 1 fetches payout details -> Fields redacted!
    m1_resp = client.get(f"/api/v1/commerce/payout-details/{creator_id}", headers=m_read_headers)
    assert m1_resp.status_code == 200
    p1 = m1_resp.json()["payout_details"]
    assert p1["payout_account_number"] == REDACTED_PAYOUT_FIELD
    assert p1["bank_routing_number"] == REDACTED_PAYOUT_FIELD
    assert p1["tax_id"] == REDACTED_PAYOUT_FIELD

    # 5. Manager 2 fetches payout details -> Unredacted!
    m2_resp = client.get(f"/api/v1/commerce/payout-details/{creator_id}", headers=m_payout_headers)
    assert m2_resp.status_code == 200
    p2 = m2_resp.json()["payout_details"]
    assert p2["payout_account_number"] == "ACCT-987654321"
    assert p2["tax_id"] == "TAX-55-999000"


@pytest.mark.asyncio
async def test_revenue_dashboard_cross_tenant_isolation(client: TestClient):
    """Verify crafted query against revenue dashboard aggregate cannot leak cross-tenant financial totals."""
    creator_a = str(uuid4())
    creator_b = str(uuid4())

    headers_a = auth_headers(creator_a)
    headers_b = auth_headers(creator_b)

    # Creator A has a $10,000 deal
    brand_a = client.post("/api/v1/commerce/brands", json={"name": "Brand A"}, headers=headers_a).json()["brand"]["id"]
    client.post("/api/v1/commerce/deals", json={"brand_id": brand_a, "title": "Deal A", "value": 10000.0}, headers=headers_a)

    # Creator B has a $2,500 deal
    brand_b = client.post("/api/v1/commerce/brands", json={"name": "Brand B"}, headers=headers_b).json()["brand"]["id"]
    client.post("/api/v1/commerce/deals", json={"brand_id": brand_b, "title": "Deal B", "value": 2500.0}, headers=headers_b)

    # Fetch Creator A revenue dashboard
    dash_a = client.get("/api/v1/commerce/revenue/dashboard", headers=headers_a).json()["dashboard"]
    assert dash_a["total_gross_deal_value"] == 10000.0

    # Fetch Creator B revenue dashboard
    dash_b = client.get("/api/v1/commerce/revenue/dashboard", headers=headers_b).json()["dashboard"]
    assert dash_b["total_gross_deal_value"] == 2500.0

    # Creator B attempts to supply target_creator_id of Creator A -> 403 Forbidden
    cross_resp = client.get(f"/api/v1/commerce/revenue/dashboard?target_creator_id={creator_a}", headers=headers_b)
    assert cross_resp.status_code == 403


@pytest.mark.asyncio
async def test_deal_state_transition_audit_logging(client: TestClient):
    """Verify state transitions enforce state machine rules and produce audit trail events."""
    creator_id = str(uuid4())
    headers = auth_headers(creator_id)

    brand_id = client.post("/api/v1/commerce/brands", json={"name": "Audit Brand"}, headers=headers).json()["brand"]["id"]
    deal_id = client.post("/api/v1/commerce/deals", json={"brand_id": brand_id, "title": "Audit Deal", "value": 1500.0}, headers=headers).json()["deal"]["id"]

    # Invalid state transition (draft directly to completed) -> 400 Bad Request
    inv_resp = client.patch(f"/api/v1/commerce/deals/{deal_id}/status", json={"new_status": "completed"}, headers=headers)
    assert inv_resp.status_code == 400

    # Valid transition: draft -> negotiation
    valid_resp = client.patch(f"/api/v1/commerce/deals/{deal_id}/status", json={"new_status": "negotiation"}, headers=headers)
    assert valid_resp.status_code == 200

    # Check Audit Logs Repository recorded 'deal_state_transition'
    audit_repo = AuditLogsRepository()
    events = audit_repo._memory_buffer
    transition_events = [e for e in events if e.get("event_type") == "deal_state_transition"]
    assert len(transition_events) > 0
    latest = transition_events[-1]
    assert latest["details"]["deal_id"] == deal_id
    assert latest["details"]["old_status"] == "draft"
    assert latest["details"]["new_status"] == "negotiation"


@pytest.mark.asyncio
async def test_invoice_generation_idempotency(client: TestClient):
    """Verify duplicate invoice generation requests with matching idempotency keys return cached invoice without double creation."""
    creator_id = str(uuid4())
    headers = auth_headers(creator_id)

    brand_id = client.post("/api/v1/commerce/brands", json={"name": "Idem Brand"}, headers=headers).json()["brand"]["id"]
    deal_id = client.post("/api/v1/commerce/deals", json={"brand_id": brand_id, "title": "Idem Deal", "value": 2000.0}, headers=headers).json()["deal"]["id"]
    deliv_id = client.post("/api/v1/commerce/deliverables", json={"deal_id": deal_id, "title": "Deliverable 1"}, headers=headers).json()["deliverable"]["id"]

    idem_key = f"idem_inv_{uuid4().hex[:8]}"

    # Request 1
    resp1 = client.post(
        "/api/v1/commerce/invoices",
        json={"deal_id": deal_id, "deliverable_id": deliv_id, "amount": 2000.0, "idempotency_key": idem_key},
        headers=headers,
    )
    assert resp1.status_code == 200
    inv1 = resp1.json()["invoice"]

    # Request 2 (Duplicate retry with matching idempotency key)
    resp2 = client.post(
        "/api/v1/commerce/invoices",
        json={"deal_id": deal_id, "deliverable_id": deliv_id, "amount": 2000.0, "idempotency_key": idem_key},
        headers=headers,
    )
    assert resp2.status_code == 200
    inv2 = resp2.json()["invoice"]

    assert inv1["id"] == inv2["id"]
    assert inv1["invoice_number"] == inv2["invoice_number"]


@pytest.mark.asyncio
async def test_read_scope_manager_blocked_from_write_actions(client: TestClient):
    """Verify that a manager with 'read' scope can view commerce data but is rejected (403) on any write/mutation action."""
    creator_id = str(uuid4())
    read_manager_id = str(uuid4())

    c_headers = auth_headers(creator_id)
    m_read_headers = auth_headers(read_manager_id)

    # 1. Creator assigns Manager with 'read' scope
    client.post(
        "/api/v1/commerce/managers/assign",
        json={"creator_id": creator_id, "manager_id": read_manager_id, "permissions_scope": ["read"], "has_financial_payout_access": False},
        headers=c_headers,
    )

    # 2. Creator creates Brand and Deal
    brand_id = client.post("/api/v1/commerce/brands", json={"name": "Read Test Brand"}, headers=c_headers).json()["brand"]["id"]
    deal_id = client.post(
        "/api/v1/commerce/deals",
        json={"brand_id": brand_id, "title": "Read Test Deal", "value": 4000.0},
        headers=c_headers,
    ).json()["deal"]["id"]

    # 3. Read manager can GET deal -> 200 OK
    get_resp = client.get(f"/api/v1/commerce/deals/{deal_id}", headers=m_read_headers)
    assert get_resp.status_code == 200

    # 4. Read manager attempts POST /deals on behalf of creator -> 403 Forbidden
    create_deal_resp = client.post(
        "/api/v1/commerce/deals",
        json={"creator_id": creator_id, "brand_id": brand_id, "title": "Unauthorized Deal", "value": 1000.0},
        headers=m_read_headers,
    )
    assert create_deal_resp.status_code == 403

    # 5. Read manager attempts deal status transition -> 403 Forbidden
    status_resp = client.patch(
        f"/api/v1/commerce/deals/{deal_id}/status",
        json={"new_status": "negotiation"},
        headers=m_read_headers,
    )
    assert status_resp.status_code == 403

    # 6. Read manager attempts deliverable creation -> 403 Forbidden
    deliv_resp = client.post(
        "/api/v1/commerce/deliverables",
        json={"deal_id": deal_id, "title": "Unauthorized Deliverable"},
        headers=m_read_headers,
    )
    assert deliv_resp.status_code == 403

    # 7. Read manager attempts invoice creation -> 403 Forbidden
    inv_resp = client.post(
        "/api/v1/commerce/invoices",
        json={"deal_id": deal_id, "deliverable_id": str(uuid4()), "amount": 4000.0},
        headers=m_read_headers,
    )
    assert inv_resp.status_code == 403


@pytest.mark.asyncio
async def test_write_scope_manager_permitted_deal_actions_but_not_admin_actions(client: TestClient):
    """Verify that a 'write' scope manager can execute operational deal/deliverable/invoice actions, but is rejected (403) on 'admin' actions."""
    creator_id = str(uuid4())
    write_manager_id = str(uuid4())

    c_headers = auth_headers(creator_id)
    m_write_headers = auth_headers(write_manager_id)

    # 1. Creator assigns Manager 1 with 'write' scope
    client.post(
        "/api/v1/commerce/managers/assign",
        json={"creator_id": creator_id, "manager_id": write_manager_id, "permissions_scope": ["write"], "has_financial_payout_access": False},
        headers=c_headers,
    )

    brand_id = client.post("/api/v1/commerce/brands", json={"name": "Write Brand"}, headers=c_headers).json()["brand"]["id"]

    # 2. Write manager can create deal -> 200 OK
    deal_resp = client.post(
        "/api/v1/commerce/deals",
        json={"creator_id": creator_id, "brand_id": brand_id, "title": "Write Manager Deal", "value": 6000.0},
        headers=m_write_headers,
    )
    assert deal_resp.status_code == 200
    deal_id = deal_resp.json()["deal"]["id"]

    # 3. Write manager can transition status -> 200 OK
    trans_resp = client.patch(
        f"/api/v1/commerce/deals/{deal_id}/status",
        json={"new_status": "negotiation"},
        headers=m_write_headers,
    )
    assert trans_resp.status_code == 200

    # 4. Write manager can create deliverable -> 200 OK
    deliv_resp = client.post(
        "/api/v1/commerce/deliverables",
        json={"deal_id": deal_id, "title": "Write Manager Video"},
        headers=m_write_headers,
    )
    assert deliv_resp.status_code == 200
    deliv_id = deliv_resp.json()["deliverable"]["id"]

    # 5. Write manager can create invoice -> 200 OK
    inv_resp = client.post(
        "/api/v1/commerce/invoices",
        json={"deal_id": deal_id, "deliverable_id": deliv_id, "amount": 6000.0},
        headers=m_write_headers,
    )
    assert inv_resp.status_code == 200

    # 6. Write manager attempts admin action (assigning another manager for creator) -> 403 Forbidden
    admin_action_resp = client.post(
        "/api/v1/commerce/managers/assign",
        json={"creator_id": creator_id, "manager_id": str(uuid4()), "permissions_scope": ["read"]},
        headers=m_write_headers,
    )
    assert admin_action_resp.status_code == 403


@pytest.mark.asyncio
async def test_revenue_dashboard_redacts_payout_figures_without_financial_access(client: TestClient):
    """Verify that revenue dashboard redacts aggregate net payout figures when manager lacks has_financial_payout_access."""
    creator_id = str(uuid4())
    no_payout_manager_id = str(uuid4())
    payout_manager_id = str(uuid4())

    c_headers = auth_headers(creator_id)
    m_no_payout_headers = auth_headers(no_payout_manager_id)
    m_payout_headers = auth_headers(payout_manager_id)

    # 1. Creator assigns Manager without payout access
    client.post(
        "/api/v1/commerce/managers/assign",
        json={"creator_id": creator_id, "manager_id": no_payout_manager_id, "permissions_scope": ["write"], "has_financial_payout_access": False},
        headers=c_headers,
    )

    # 2. Creator assigns Manager WITH payout access
    client.post(
        "/api/v1/commerce/managers/assign",
        json={"creator_id": creator_id, "manager_id": payout_manager_id, "permissions_scope": ["write"], "has_financial_payout_access": True},
        headers=c_headers,
    )

    # 3. Creator creates deal and invoice
    brand_id = client.post("/api/v1/commerce/brands", json={"name": "Dash Brand"}, headers=c_headers).json()["brand"]["id"]
    deal_id = client.post(
        "/api/v1/commerce/deals",
        json={"brand_id": brand_id, "title": "Dash Deal", "value": 8000.0},
        headers=c_headers,
    ).json()["deal"]["id"]
    deliv_id = client.post(
        "/api/v1/commerce/deliverables",
        json={"deal_id": deal_id, "title": "Dash Video"},
        headers=c_headers,
    ).json()["deliverable"]["id"]
    client.post(
        "/api/v1/commerce/invoices",
        json={"deal_id": deal_id, "deliverable_id": deliv_id, "amount": 8000.0},
        headers=c_headers,
    )

    # 4. Manager WITHOUT payout access views dashboard -> Payout aggregates redacted
    dash_no_payout = client.get(
        f"/api/v1/commerce/revenue/dashboard?target_creator_id={creator_id}",
        headers=m_no_payout_headers,
    ).json()["dashboard"]

    assert dash_no_payout["total_gross_deal_value"] == 8000.0
    assert dash_no_payout["total_net_payout"] == REDACTED_PAYOUT_FIELD
    assert dash_no_payout["pending_payouts"] == REDACTED_PAYOUT_FIELD
    assert dash_no_payout["revenue_by_brand"][brand_id]["net_payout"] == REDACTED_PAYOUT_FIELD
    assert dash_no_payout["revenue_by_brand"][brand_id]["gross_deal_value"] == 8000.0

    # 5. Manager WITH payout access views dashboard -> Payout aggregates unredacted
    dash_payout = client.get(
        f"/api/v1/commerce/revenue/dashboard?target_creator_id={creator_id}",
        headers=m_payout_headers,
    ).json()["dashboard"]

    assert dash_payout["total_gross_deal_value"] == 8000.0
    assert isinstance(dash_payout["total_net_payout"], (int, float))
    assert isinstance(dash_payout["pending_payouts"], (int, float))
    assert isinstance(dash_payout["revenue_by_brand"][brand_id]["net_payout"], (int, float))


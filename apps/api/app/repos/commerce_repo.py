"""Commerce Repository.

Manages Brands, Contacts, Campaigns, Deals, Deliverables, Contracts, Invoices, and Payout Records.
Enforces deal state machine rules and synchronous audit logging for deal state transitions & invoice creation.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException, status

from app.repos.audit_logs_repo import AuditLogsRepository
from app.repos.supabase_client import get_supabase_client

logger = logging.getLogger(__name__)

# Valid state machine transitions for brand deals
DEAL_STATE_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"negotiation", "cancelled"},
    "negotiation": {"signed", "draft", "cancelled"},
    "signed": {"in_production", "cancelled"},
    "in_production": {"delivered", "cancelled"},
    "delivered": {"completed", "cancelled"},
    "completed": set(),
    "cancelled": set(),
}

# In-memory store fallback for test execution and offline mode
_in_memory_brands: dict[str, dict[str, Any]] = {}
_in_memory_contacts: dict[str, dict[str, Any]] = {}
_in_memory_campaigns: dict[str, dict[str, Any]] = {}
_in_memory_deals: dict[str, dict[str, Any]] = {}
_in_memory_deliverables: dict[str, dict[str, Any]] = {}
_in_memory_contracts: dict[str, dict[str, Any]] = {}
_in_memory_invoices: dict[str, dict[str, Any]] = {}
_in_memory_payouts: dict[str, dict[str, Any]] = {}


class CommerceRepository:
    """Repository managing the full Commerce domain lifecycle and financial state transitions."""

    def __init__(self) -> None:
        raw_client = get_supabase_client()
        self.client = getattr(raw_client, "client", raw_client)
        self.audit_repo = AuditLogsRepository()

    # --- BRANDS & CONTACTS & CAMPAIGNS ---

    async def create_brand(
        self, tenant_id: UUID, name: str, website: str | None = None, industry: str | None = None
    ) -> dict[str, Any]:
        brand_id = str(uuid4())
        now_str = datetime.now(timezone.utc).isoformat()

        record = {
            "id": brand_id,
            "tenant_id": str(tenant_id),
            "name": name,
            "website": website,
            "industry": industry or "general",
            "created_at": now_str,
        }
        _in_memory_brands[brand_id] = record
        return record

    async def get_brand(self, brand_id: str) -> dict[str, Any] | None:
        return _in_memory_brands.get(brand_id)

    async def list_brands(self, tenant_id: UUID) -> list[dict[str, Any]]:
        return [b for b in _in_memory_brands.values() if b.get("tenant_id") == str(tenant_id)]

    async def create_campaign(
        self, tenant_id: UUID, brand_id: str, title: str, budget: float = 0.0
    ) -> dict[str, Any]:
        campaign_id = str(uuid4())
        now_str = datetime.now(timezone.utc).isoformat()

        record = {
            "id": campaign_id,
            "tenant_id": str(tenant_id),
            "brand_id": brand_id,
            "title": title,
            "budget": float(budget),
            "status": "active",
            "created_at": now_str,
        }
        _in_memory_campaigns[campaign_id] = record
        return record

    # --- DEALS & DELIVERABLES ---

    async def create_deal(
        self,
        creator_id: UUID,
        brand_id: str,
        title: str,
        value: float,
        manager_id: UUID | None = None,
        campaign_id: str | None = None,
        currency: str = "USD",
        terms: str | None = None,
    ) -> dict[str, Any]:
        deal_id = str(uuid4())
        now_str = datetime.now(timezone.utc).isoformat()

        record = {
            "id": deal_id,
            "creator_id": str(creator_id),
            "manager_id": str(manager_id) if manager_id else None,
            "brand_id": brand_id,
            "campaign_id": campaign_id,
            "title": title,
            "value": float(value),
            "currency": currency,
            "status": "draft",
            "terms": terms or "Standard sponsorship terms",
            "created_at": now_str,
            "updated_at": now_str,
        }
        _in_memory_deals[deal_id] = record

        # Audit event on deal creation
        self.audit_repo.log_event_sync(
            event_type="deal_created",
            user_id=creator_id,
            resource_type="deal",
            details={"deal_id": deal_id, "title": title, "value": value},
        )
        return record

    async def get_deal(self, deal_id: str) -> dict[str, Any] | None:
        return _in_memory_deals.get(deal_id)

    async def list_deals_by_creator(self, creator_id: UUID) -> list[dict[str, Any]]:
        return [d for d in _in_memory_deals.values() if d.get("creator_id") == str(creator_id)]

    async def transition_deal_status(
        self, deal_id: str, actor_id: UUID, new_status: str
    ) -> dict[str, Any]:
        deal = await self.get_deal(deal_id)
        if not deal:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Deal '{deal_id}' not found.",
            )

        current_status = deal["status"]
        if new_status not in DEAL_STATE_TRANSITIONS.get(current_status, set()):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid deal transition from '{current_status}' to '{new_status}'.",
            )

        now_str = datetime.now(timezone.utc).isoformat()
        deal["status"] = new_status
        deal["updated_at"] = now_str

        # Synchronous Audit Trail for deal state transitions
        self.audit_repo.log_event_sync(
            event_type="deal_state_transition",
            user_id=actor_id,
            resource_type="deal",
            details={
                "deal_id": deal_id,
                "old_status": current_status,
                "new_status": new_status,
                "creator_id": deal["creator_id"],
            },
        )
        return deal

    async def create_deliverable(
        self,
        deal_id: str,
        creator_id: UUID,
        title: str,
        platform: str = "youtube",
        compensation: float = 0.0,
    ) -> dict[str, Any]:
        deliverable_id = str(uuid4())
        now_str = datetime.now(timezone.utc).isoformat()

        record = {
            "id": deliverable_id,
            "deal_id": deal_id,
            "creator_id": str(creator_id),
            "title": title,
            "platform": platform,
            "status": "pending",
            "compensation": float(compensation),
            "created_at": now_str,
            "updated_at": now_str,
        }
        _in_memory_deliverables[deliverable_id] = record
        return record

    async def update_deliverable_status(
        self, deliverable_id: str, status_val: str
    ) -> dict[str, Any]:
        deliverable = _in_memory_deliverables.get(deliverable_id)
        if not deliverable:
            raise HTTPException(status_code=404, detail="Deliverable not found")

        deliverable["status"] = status_val
        deliverable["updated_at"] = datetime.now(timezone.utc).isoformat()
        return deliverable

    # --- INVOICES & IDEMPOTENCY & AUDITING ---

    async def create_invoice(
        self,
        creator_id: UUID,
        deal_id: str,
        deliverable_id: str,
        amount: float,
        currency: str = "USD",
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Create invoice with idempotency key deduplication and synchronous audit logging."""
        # 1. Idempotency Check
        if idempotency_key:
            for inv in _in_memory_invoices.values():
                if inv.get("idempotency_key") == idempotency_key and inv.get("creator_id") == str(creator_id):
                    logger.info("Returning cached invoice for key %s", idempotency_key)
                    return inv

        invoice_id = str(uuid4())
        inv_num = f"INV-{creator_id.hex[:4].upper()}-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{len(_in_memory_invoices) + 1}"
        now_str = datetime.now(timezone.utc).isoformat()

        record = {
            "id": invoice_id,
            "invoice_number": inv_num,
            "creator_id": str(creator_id),
            "deal_id": deal_id,
            "deliverable_id": deliverable_id,
            "amount": float(amount),
            "currency": currency,
            "status": "issued",
            "issued_at": now_str,
            "idempotency_key": idempotency_key,
            "created_at": now_str,
        }
        _in_memory_invoices[invoice_id] = record

        # Audit Trail for invoice creation
        self.audit_repo.log_event_sync(
            event_type="invoice_created",
            user_id=creator_id,
            resource_type="invoice",
            details={
                "invoice_id": invoice_id,
                "invoice_number": inv_num,
                "deal_id": deal_id,
                "amount": amount,
                "idempotency_key": idempotency_key,
            },
        )
        return record

    async def get_invoice(self, invoice_id: str) -> dict[str, Any] | None:
        return _in_memory_invoices.get(invoice_id)

    async def list_invoices_by_creator(self, creator_id: UUID) -> list[dict[str, Any]]:
        return [i for i in _in_memory_invoices.values() if i.get("creator_id") == str(creator_id)]

    # --- SENSITIVE PAYOUT & BANK DETAILS ---

    async def set_payout_details(
        self,
        creator_id: UUID,
        payout_account_number: str,
        bank_routing_number: str,
        tax_id: str,
    ) -> dict[str, Any]:
        """Save sensitive financial payout details for a creator."""
        now_str = datetime.now(timezone.utc).isoformat()
        record = {
            "creator_id": str(creator_id),
            "payout_account_number": payout_account_number,
            "bank_routing_number": bank_routing_number,
            "tax_id": tax_id,
            "updated_at": now_str,
        }
        _in_memory_payouts[str(creator_id)] = record
        return record

    async def get_payout_details(self, creator_id: UUID) -> dict[str, Any] | None:
        return _in_memory_payouts.get(str(creator_id))

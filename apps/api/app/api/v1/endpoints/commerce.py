"""FastAPI endpoints for Commerce domain (Brands, Campaigns, Deals, Deliverables, Invoices, Payouts, and Revenue Dashboard)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field

from app.core.dependencies import get_current_user_id
from app.repos.commerce_repo import CommerceRepository
from app.repos.manager_assignments_repo import ManagerAssignmentsRepository
from app.services.financial_permission_service import FinancialPermissionService
from app.services.revenue_dashboard_service import RevenueDashboardService

router = APIRouter()
commerce_repo = CommerceRepository()
assignments_repo = ManagerAssignmentsRepository()
financial_perm_service = FinancialPermissionService(manager_assignments_repo=assignments_repo)
dashboard_service = RevenueDashboardService(commerce_repo=commerce_repo, assignments_repo=assignments_repo)

# --- REQUEST SCHEMAS ---

class AssignManagerRequest(BaseModel):
    creator_id: UUID
    manager_id: UUID | None = None
    permissions_scope: list[str] | None = None
    has_financial_payout_access: bool = False


class CreateBrandRequest(BaseModel):
    name: str
    website: str | None = None
    industry: str | None = None


class CreateCampaignRequest(BaseModel):
    brand_id: str
    title: str
    budget: float = 0.0


class CreateDealRequest(BaseModel):
    creator_id: UUID | None = None
    brand_id: str
    title: str
    value: float
    campaign_id: str | None = None
    currency: str = "USD"
    terms: str | None = None


class TransitionDealStatusRequest(BaseModel):
    new_status: str


class CreateDeliverableRequest(BaseModel):
    deal_id: str
    title: str
    platform: str = "youtube"
    compensation: float = 0.0


class CreateInvoiceRequest(BaseModel):
    deal_id: str
    deliverable_id: str
    amount: float
    currency: str = "USD"
    idempotency_key: str | None = None


class SetPayoutDetailsRequest(BaseModel):
    payout_account_number: str
    bank_routing_number: str
    tax_id: str


# --- ENDPOINTS ---

@router.post("/managers/assign")
async def assign_manager(
    req: AssignManagerRequest,
    user_id: UUID = Depends(get_current_user_id),
) -> dict[str, Any]:
    """Assign a manager to a creator with explicit permission scope and financial payout access."""
    target_manager_id = req.manager_id or user_id

    # User assigning must be either the creator themselves or a manager holding 'admin' scope for that creator
    if user_id != req.creator_id:
        has_admin = await assignments_repo.verify_manager_access(
            manager_id=user_id, creator_id=req.creator_id, required_permission="admin"
        )
        if not has_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Admin permission required to manage assignments for this creator.",
            )

    assignment = await assignments_repo.assign_manager(
        manager_id=target_manager_id,
        creator_id=req.creator_id,
        permissions_scope=req.permissions_scope,
        has_financial_payout_access=req.has_financial_payout_access,
    )
    return {"status": "success", "assignment": assignment}


@router.post("/brands")
async def create_brand(
    req: CreateBrandRequest,
    user_id: UUID = Depends(get_current_user_id),
) -> dict[str, Any]:
    """Create counterparty brand entity."""
    brand = await commerce_repo.create_brand(
        tenant_id=user_id, name=req.name, website=req.website, industry=req.industry
    )
    return {"status": "success", "brand": brand}


@router.get("/brands")
async def list_brands(
    user_id: UUID = Depends(get_current_user_id),
) -> dict[str, Any]:
    """List brands for workspace tenant."""
    brands = await commerce_repo.list_brands(user_id)
    return {"status": "success", "brands": brands}


@router.post("/campaigns")
async def create_campaign(
    req: CreateCampaignRequest,
    user_id: UUID = Depends(get_current_user_id),
) -> dict[str, Any]:
    """Create marketing campaign for a brand."""
    campaign = await commerce_repo.create_campaign(
        tenant_id=user_id, brand_id=req.brand_id, title=req.title, budget=req.budget
    )
    return {"status": "success", "campaign": campaign}


@router.post("/deals")
async def create_deal(
    req: CreateDealRequest,
    user_id: UUID = Depends(get_current_user_id),
) -> dict[str, Any]:
    """Create a brand sponsorship deal."""
    target_creator_id = req.creator_id or user_id
    manager_id = user_id if target_creator_id != user_id else None

    # If manager is creating for a creator, verify assignment
    if target_creator_id != user_id:
        has_access = await assignments_repo.verify_manager_access(
            manager_id=user_id, creator_id=target_creator_id, required_permission="deals:write"
        )
        if not has_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Unassigned manager cannot create deals for this creator.",
            )

    deal = await commerce_repo.create_deal(
        creator_id=target_creator_id,
        manager_id=manager_id,
        brand_id=req.brand_id,
        title=req.title,
        value=req.value,
        campaign_id=req.campaign_id,
        currency=req.currency,
        terms=req.terms,
    )
    return {"status": "success", "deal": deal}


@router.get("/deals/{deal_id}")
async def get_deal(
    deal_id: str,
    user_id: UUID = Depends(get_current_user_id),
) -> dict[str, Any]:
    """Fetch brand deal with manager assignment validation."""
    deal = await commerce_repo.get_deal(deal_id)
    if not deal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")

    target_creator_id = UUID(deal["creator_id"])
    if user_id != target_creator_id:
        has_access = await assignments_repo.verify_manager_access(
            manager_id=user_id, creator_id=target_creator_id, required_permission="deals:read"
        )
        if not has_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Unassigned manager cannot view this deal.",
            )

    return {"status": "success", "deal": deal}


@router.patch("/deals/{deal_id}/status")
async def transition_deal_status(
    deal_id: str,
    req: TransitionDealStatusRequest,
    user_id: UUID = Depends(get_current_user_id),
) -> dict[str, Any]:
    """Transition deal status with state-machine validation and audit event logging."""
    deal = await commerce_repo.get_deal(deal_id)
    if not deal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")

    target_creator_id = UUID(deal["creator_id"])
    if user_id != target_creator_id:
        has_access = await assignments_repo.verify_manager_access(
            manager_id=user_id, creator_id=target_creator_id, required_permission="deals:write"
        )
        if not has_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Unassigned manager cannot transition deal status.",
            )

    updated_deal = await commerce_repo.transition_deal_status(
        deal_id=deal_id, actor_id=user_id, new_status=req.new_status
    )
    return {"status": "success", "deal": updated_deal}


@router.post("/deliverables")
async def create_deliverable(
    req: CreateDeliverableRequest,
    user_id: UUID = Depends(get_current_user_id),
) -> dict[str, Any]:
    """Assign a deliverable to a deal."""
    deal = await commerce_repo.get_deal(req.deal_id)
    if not deal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")

    target_creator_id = UUID(deal["creator_id"])
    if user_id != target_creator_id:
        has_access = await assignments_repo.verify_manager_access(
            manager_id=user_id, creator_id=target_creator_id, required_permission="deliverables:write"
        )
        if not has_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Unassigned manager cannot assign deliverables.",
            )

    deliverable = await commerce_repo.create_deliverable(
        deal_id=req.deal_id,
        creator_id=target_creator_id,
        title=req.title,
        platform=req.platform,
        compensation=req.compensation,
    )
    return {"status": "success", "deliverable": deliverable}


@router.post("/invoices")
async def create_invoice(
    req: CreateInvoiceRequest,
    x_idempotency_key: str | None = Header(None, alias="X-Idempotency-Key"),
    user_id: UUID = Depends(get_current_user_id),
) -> dict[str, Any]:
    """Create invoice for completed deliverable with idempotency protection and audit logging."""
    idem_key = x_idempotency_key or req.idempotency_key

    deal = await commerce_repo.get_deal(req.deal_id)
    if not deal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")

    target_creator_id = UUID(deal["creator_id"])
    if user_id != target_creator_id:
        has_access = await assignments_repo.verify_manager_access(
            manager_id=user_id, creator_id=target_creator_id, required_permission="invoices:write"
        )
        if not has_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Unassigned manager cannot generate invoices.",
            )

    invoice = await commerce_repo.create_invoice(
        creator_id=target_creator_id,
        deal_id=req.deal_id,
        deliverable_id=req.deliverable_id,
        amount=req.amount,
        currency=req.currency,
        idempotency_key=idem_key,
    )
    return {"status": "success", "invoice": invoice}


@router.post("/payout-details")
async def set_payout_details(
    req: SetPayoutDetailsRequest,
    user_id: UUID = Depends(get_current_user_id),
) -> dict[str, Any]:
    """Save sensitive payout details for creator account."""
    record = await commerce_repo.set_payout_details(
        creator_id=user_id,
        payout_account_number=req.payout_account_number,
        bank_routing_number=req.bank_routing_number,
        tax_id=req.tax_id,
    )
    return {"status": "success", "payout_details": record}


@router.get("/payout-details/{target_creator_id}")
async def get_payout_details(
    target_creator_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
) -> dict[str, Any]:
    """Fetch payout details with field-level financial permission restriction."""
    raw_payout = await commerce_repo.get_payout_details(target_creator_id)
    if not raw_payout:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payout details not found")

    if user_id != target_creator_id:
        has_manager_access = await assignments_repo.verify_manager_access(
            manager_id=user_id, creator_id=target_creator_id
        )
        if not has_manager_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Unassigned manager cannot view payout details.",
            )

    sanitized_payout = await financial_perm_service.authorize_and_redact_payout_data(
        requesting_user_id=user_id,
        target_creator_id=target_creator_id,
        raw_payout_data=raw_payout,
    )
    return {"status": "success", "payout_details": sanitized_payout}


@router.get("/revenue/dashboard")
async def get_revenue_dashboard(
    target_creator_id: UUID | None = None,
    user_id: UUID = Depends(get_current_user_id),
) -> dict[str, Any]:
    """Fetch tenant-isolated revenue dashboard aggregations."""
    creator_id = target_creator_id or user_id
    metrics = await dashboard_service.get_dashboard_metrics(
        requesting_user_id=user_id, target_creator_id=creator_id
    )
    return {"status": "success", "dashboard": metrics}

"""Revenue Dashboard Service.

Provides tenant-isolated cross-cutting revenue, deal, and invoice aggregations
with field-level financial permission restriction.
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status

from app.repos.commerce_repo import CommerceRepository
from app.repos.manager_assignments_repo import ManagerAssignmentsRepository
from app.services.financial_permission_service import REDACTED_PAYOUT_FIELD

logger = logging.getLogger(__name__)


class RevenueDashboardService:
    """Computes aggregated revenue analytics with strict tenant isolation and field-level permission checks."""

    def __init__(
        self,
        commerce_repo: CommerceRepository | None = None,
        assignments_repo: ManagerAssignmentsRepository | None = None,
    ) -> None:
        self.commerce_repo = commerce_repo or CommerceRepository()
        self.assignments_repo = assignments_repo or ManagerAssignmentsRepository()

    async def get_dashboard_metrics(
        self, requesting_user_id: UUID, target_creator_id: UUID
    ) -> dict[str, Any]:
        """Fetch tenant-isolated revenue dashboard metrics.
        
        Guarantees that queries for target_creator_id never include records from other creators.
        """
        # 1. Manager Access Check
        if str(requesting_user_id) != str(target_creator_id):
            has_access = await self.assignments_repo.verify_manager_access(
                manager_id=requesting_user_id, creator_id=target_creator_id
            )
            if not has_access:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: Manager is not assigned to this creator.",
                )

        # 2. Strict Tenant-Isolated Data Retrieval
        deals = await self.commerce_repo.list_deals_by_creator(target_creator_id)
        invoices = await self.commerce_repo.list_invoices_by_creator(target_creator_id)

        # Ensure double isolation check (hard assertion)
        deals = [d for d in deals if str(d.get("creator_id")) == str(target_creator_id)]
        invoices = [i for i in invoices if str(i.get("creator_id")) == str(target_creator_id)]

        # 3. Aggregations
        total_gross_deal_value = sum(float(d.get("value", 0.0)) for d in deals)
        total_invoiced_amount = sum(float(i.get("amount", 0.0)) for i in invoices if i.get("status") == "issued")
        total_paid_amount = sum(float(i.get("amount", 0.0)) for i in invoices if i.get("status") == "paid")
        pending_payouts_amount = sum(float(i.get("amount", 0.0)) for i in invoices if i.get("status") in ["issued", "draft"])

        deals_count_by_status: dict[str, int] = {}
        for d in deals:
            st = d.get("status", "unknown")
            deals_count_by_status[st] = deals_count_by_status.get(st, 0) + 1

        revenue_by_brand: dict[str, Any] = {}
        for d in deals:
            brand_id = str(d.get("brand_id", "unknown"))
            val = float(d.get("value", 0.0))
            if brand_id not in revenue_by_brand:
                revenue_by_brand[brand_id] = {"gross_deal_value": 0.0, "net_payout": 0.0}
            revenue_by_brand[brand_id]["gross_deal_value"] += val
            revenue_by_brand[brand_id]["net_payout"] += val * 0.85

        # 4. Field-Level Payout Permission Scoping
        has_payout_access = await self.assignments_repo.verify_payout_access(
            user_id=requesting_user_id, creator_id=target_creator_id
        )

        net_payout_total: float | str = round(total_paid_amount * 0.85, 2)
        pending_payouts_total: float | str = round(pending_payouts_amount * 0.85, 2)

        if not has_payout_access:
            net_payout_total = REDACTED_PAYOUT_FIELD
            pending_payouts_total = REDACTED_PAYOUT_FIELD
            for brand_id in revenue_by_brand:
                revenue_by_brand[brand_id]["net_payout"] = REDACTED_PAYOUT_FIELD
        else:
            for brand_id in revenue_by_brand:
                revenue_by_brand[brand_id]["gross_deal_value"] = round(revenue_by_brand[brand_id]["gross_deal_value"], 2)
                revenue_by_brand[brand_id]["net_payout"] = round(revenue_by_brand[brand_id]["net_payout"], 2)

        return {
            "creator_id": str(target_creator_id),
            "total_gross_deal_value": round(total_gross_deal_value, 2),
            "total_invoiced_amount": round(total_invoiced_amount, 2),
            "total_paid_amount": round(total_paid_amount, 2),
            "total_net_payout": net_payout_total,
            "pending_payouts": pending_payouts_total,
            "deals_count": len(deals),
            "invoices_count": len(invoices),
            "deals_by_status": deals_count_by_status,
            "revenue_by_brand": revenue_by_brand,
            "has_payout_access": has_payout_access,
        }

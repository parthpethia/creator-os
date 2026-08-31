"""Non-engineer Support & Operational Diagnostic Endpoint.

Provides support and ops staff with structured lookup capabilities:
  - Account status & connected platforms
  - Recent workflow execution failures
  - Content publishing history
  - Invoice history & financial deal summaries
  - Real-time alert status & test alert trigger
"""

from typing import Annotated, Any, Dict, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from app.core.dependencies import get_current_user_id
from app.services.alert_manager_service import alert_manager
from app.services.factory import (
    deals_repo,
    deliverables_repo,
    invoices_repo,
    manager_assignments_repo,
    usage_logs_repo,
)

router = APIRouter(prefix="/ops/support", tags=["support_ops"])


@router.get("/creator-lookup")
async def lookup_creator_account(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    creator_id: UUID = Query(..., description="Target creator user ID to inspect"),
) -> Dict[str, Any]:
    """Support lookup for non-engineering staff.

    Allows verified operators to view creator diagnostic details:
    - Manager assignments & access privileges
    - Recent operational usage logs / workflow failures
    - Deals, deliverables & invoice summary
    """
    # 1. Fetch manager assignments
    assignments = await manager_assignments_repo.list_managers_by_creator(creator_id)

    # 2. Fetch recent usage / error logs
    usage_history = usage_logs_repo.get_recent_logs(user_id=creator_id, limit=20)
    failed_logs = [log for log in usage_history if "failure" in str(log.get("action", "")).lower() or "error" in str(log.get("action", "")).lower()]

    # 3. Fetch deals & invoices summary
    deals = await deals_repo.list_deals_by_creator(creator_id)
    invoices = await invoices_repo.list_invoices_by_creator(creator_id)

    return {
        "status": "success",
        "creator_id": str(creator_id),
        "assignments_count": len(assignments),
        "manager_assignments": assignments,
        "deals_summary": {
            "total_deals": len(deals),
            "deal_ids": [str(d.get("id")) for d in deals if isinstance(d, dict) and d.get("id")],
        },
        "invoices_summary": {
            "total_invoices": len(invoices),
            "statuses": [i.get("status") for i in invoices if isinstance(i, dict) and i.get("status")],
        },
        "recent_failed_events": failed_logs,
        "recent_alerts": alert_manager.get_recent_alerts(limit=10),
    }


@router.post("/trigger-test-alert", status_code=200)
async def trigger_test_alert(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> Dict[str, Any]:
    """Trigger a synthetic test alert to verify real-time monitoring and alerting."""
    record = alert_manager.trigger_test_alert()
    return {
        "status": "alert_dispatched",
        "alert": record,
    }


class ReceiptResolveRequest(BaseModel):
    creator_id: UUID
    target_status: str
    reason: str
    platform_post_id: Optional[str] = None


@router.patch("/receipts/{receipt_id}/resolve", status_code=200)
async def resolve_publication_receipt_override(
    receipt_id: str,
    payload: ReceiptResolveRequest,
    operator_id: Annotated[UUID, Depends(get_current_user_id)],
) -> Dict[str, Any]:
    """Manually resolve a stuck or in-flight publication receipt with strict audit logging."""
    from app.services.publishing_service import PublishingService

    pub_service = PublishingService()
    updated = await pub_service.resolve_receipt_override(
        operator_id=operator_id,
        creator_id=payload.creator_id,
        receipt_id=receipt_id,
        target_status=payload.target_status,
        reason=payload.reason,
        platform_post_id=payload.platform_post_id,
    )
    return {
        "status": "success",
        "receipt_id": receipt_id,
        "target_status": payload.target_status,
        "reason": payload.reason,
        "receipt": updated,
    }


"""Financial Permission Service.

Enforces field-level financial permission restriction, distinguishing general deal/invoice
visibility from sensitive payout account data, tax IDs, and net financial transfers.
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status

from app.repos.audit_logs_repo import AuditLogsRepository
from app.repos.manager_assignments_repo import ManagerAssignmentsRepository

logger = logging.getLogger(__name__)

REDACTED_PAYOUT_FIELD = "[REDACTED_FINANCIAL_PAYOUT_ACCESS_REQUIRED]"


class FinancialPermissionService:
    """Evaluates workspace role permissions and applies field-level redaction on sensitive payout data."""

    def __init__(self, manager_assignments_repo: ManagerAssignmentsRepository | None = None) -> None:
        self.assignments_repo = manager_assignments_repo or ManagerAssignmentsRepository()
        self.audit_repo = AuditLogsRepository()

    async def authorize_and_redact_payout_data(
        self,
        requesting_user_id: UUID,
        target_creator_id: UUID,
        raw_payout_data: dict[str, Any],
    ) -> dict[str, Any]:
        """Verify access and redact sensitive payout fields if requester lacks explicit payout authorization.
        
        Field-level permission restriction: Deal terms visibility does NOT automatically grant payout access.
        """
        has_payout_access = await self.assignments_repo.verify_payout_access(
            user_id=requesting_user_id, creator_id=target_creator_id
        )

        if not has_payout_access:
            # Audit field-level access restriction/denial event
            self.audit_repo.log_event_sync(
                event_type="authz_denial",
                user_id=requesting_user_id,
                resource_type="financial_payout_data",
                details={
                    "target_creator": str(target_creator_id),
                    "reason": "Missing has_financial_payout_access permission",
                },
            )

        sanitized = dict(raw_payout_data)
        sensitive_fields = ["payout_account_number", "bank_routing_number", "tax_id", "net_payout_amount"]

        for field in sensitive_fields:
            if field in sanitized and not has_payout_access:
                sanitized[field] = REDACTED_PAYOUT_FIELD

        return sanitized

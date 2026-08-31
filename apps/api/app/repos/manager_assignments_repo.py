"""Manager Assignments Repository.

Manages workspace manager-to-creator relationships, permission scoping,
and field-level financial payout authorization gating.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from app.repos.supabase_client import get_supabase_client

logger = logging.getLogger(__name__)

# Fallback store for test execution and offline environments
_in_memory_manager_assignments: dict[str, dict[str, Any]] = {}


class ManagerAssignmentsRepository:
    """Repository for managing manager role assignments and creator data access permissions."""

    def __init__(self) -> None:
        raw_client = get_supabase_client()
        self.client = getattr(raw_client, "client", raw_client)

    async def assign_manager(
        self,
        manager_id: UUID,
        creator_id: UUID,
        permissions_scope: list[str] | None = None,
        has_financial_payout_access: bool = False,
    ) -> dict[str, Any]:
        """Assign a manager to a creator with explicit permission scoping and payout access flag."""
        assignment_id = str(uuid4())
        now_str = datetime.now(timezone.utc).isoformat()
        scope = permissions_scope or [
            "deals:read",
            "deals:write",
            "deliverables:read",
            "deliverables:write",
            "invoices:read",
            "invoices:write",
        ]

        record = {
            "id": assignment_id,
            "manager_id": str(manager_id),
            "creator_id": str(creator_id),
            "permissions_scope": scope,
            "has_financial_payout_access": has_financial_payout_access,
            "created_at": now_str,
            "updated_at": now_str,
        }

        key = f"{manager_id}:{creator_id}"
        _in_memory_manager_assignments[key] = record

        if self.client:
            try:
                res = self.client.table("manager_assignments").upsert(record, on_conflict="manager_id,creator_id").execute()
                if res.data:
                    return res.data[0]
            except Exception as e:
                logger.warning("Supabase insert for manager assignment failed (using memory store): %s", e)

        return record

    async def get_assignment(self, manager_id: UUID, creator_id: UUID) -> dict[str, Any] | None:
        """Retrieve active manager assignment for a specific creator."""
        key = f"{manager_id}:{creator_id}"
        if key in _in_memory_manager_assignments:
            return _in_memory_manager_assignments[key]

        if self.client:
            try:
                res = (
                    self.client.table("manager_assignments")
                    .select("*")
                    .eq("manager_id", str(manager_id))
                    .eq("creator_id", str(creator_id))
                    .execute()
                )
                if res.data:
                    return res.data[0]
            except Exception as e:
                logger.warning("Supabase get_assignment failed: %s", e)

        return None

    async def list_assigned_creator_ids(self, manager_id: UUID) -> list[UUID]:
        """List all creator UUIDs assigned to a manager."""
        mem_ids = [
            UUID(r["creator_id"])
            for r in _in_memory_manager_assignments.values()
            if r["manager_id"] == str(manager_id)
        ]

        if self.client:
            try:
                res = (
                    self.client.table("manager_assignments")
                    .select("creator_id")
                    .eq("manager_id", str(manager_id))
                    .execute()
                )
                if res.data:
                    return [UUID(r["creator_id"]) for r in res.data]
            except Exception as e:
                logger.warning("Supabase list_assigned_creator_ids failed: %s", e)

        return mem_ids

    async def list_managers_by_creator(self, creator_id: UUID) -> list[dict[str, Any]]:
        """List all manager assignments for a creator."""
        mem_assignments = [
            r for r in _in_memory_manager_assignments.values()
            if r["creator_id"] == str(creator_id)
        ]
        if self.client:
            try:
                res = (
                    self.client.table("manager_assignments")
                    .select("*")
                    .eq("creator_id", str(creator_id))
                    .execute()
                )
                if res.data:
                    return res.data
            except Exception as e:
                logger.warning("Supabase list_managers_by_creator failed: %s", e)
        return mem_assignments

    async def verify_manager_access(
        self, manager_id: UUID, creator_id: UUID, required_permission: str | None = None
    ) -> bool:
        """Verify whether a manager is assigned to a creator and holds the required permission.

        Scope Boundaries:
        - 'read': Read-only visibility over creator deals, deliverables, invoices, and revenue dashboard.
          Blocked (403) on all mutation/write endpoints.
        - 'write': Operational read & write management over deals, deliverables, deal status transitions,
          and invoices. Blocked (403) on administrative manager assignment endpoints ('admin').
        - 'admin': Full operational read & write capability PLUS workspace administration rights, including
          assigning additional managers, modifying permissions_scope, and adjusting financial access flags.
        """
        if str(manager_id) == str(creator_id):
            return True  # Creator always has access to their own data

        assignment = await self.get_assignment(manager_id, creator_id)
        if not assignment:
            from app.services.alert_manager_service import alert_manager
            alert_manager.dispatch_alert(
                category="security",
                severity="WARNING",
                title="Unassigned Manager Access Denied",
                details={
                    "manager_id": str(manager_id),
                    "creator_id": str(creator_id),
                    "required_permission": required_permission,
                },
                creator_id=creator_id,
            )
            return False

        if required_permission:
            scope = assignment.get("permissions_scope", [])

            # 'admin' or 'all' grants all permissions
            if "admin" in scope or "all" in scope:
                return True

            # If admin permission required, non-admin scope is rejected
            if required_permission in ["admin", "assignments:admin", "managers:assign"]:
                from app.services.alert_manager_service import alert_manager
                alert_manager.dispatch_alert(
                    category="security",
                    severity="WARNING",
                    title="Security Scope Escalation Blocked: Admin Scope Required",
                    details={
                        "manager_id": str(manager_id),
                        "creator_id": str(creator_id),
                        "granted_scope": scope,
                    },
                    creator_id=creator_id,
                )
                return False

            # 'write' scope grants all operational read/write permissions (excluding admin)
            if "write" in scope:
                return True

            # 'read' scope grants read-only permissions
            if "read" in scope:
                if required_permission.endswith(":read") or required_permission in ["read", "dashboard:read"]:
                    return True
                from app.services.alert_manager_service import alert_manager
                alert_manager.dispatch_alert(
                    category="security",
                    severity="WARNING",
                    title="Security Scope Escalation Blocked: Read-Only Manager Attempted Write Action",
                    details={
                        "manager_id": str(manager_id),
                        "creator_id": str(creator_id),
                        "required_permission": required_permission,
                        "granted_scope": scope,
                    },
                    creator_id=creator_id,
                )
                return False

            # Granular permission fallback check
            has_granular = required_permission in scope
            if not has_granular:
                from app.services.alert_manager_service import alert_manager
                alert_manager.dispatch_alert(
                    category="security",
                    severity="WARNING",
                    title="Security Permission Scope Denied",
                    details={
                        "manager_id": str(manager_id),
                        "creator_id": str(creator_id),
                        "required_permission": required_permission,
                        "granted_scope": scope,
                    },
                    creator_id=creator_id,
                )
            return has_granular

        return True

    async def verify_payout_access(self, user_id: UUID, creator_id: UUID) -> bool:
        """Check if user has permission to view sensitive financial payout data (bank details, tax IDs)."""
        if str(user_id) == str(creator_id):
            return True  # Creator always has payout access to their own account

        assignment = await self.get_assignment(user_id, creator_id)
        if not assignment:
            return False

        return bool(assignment.get("has_financial_payout_access", False))

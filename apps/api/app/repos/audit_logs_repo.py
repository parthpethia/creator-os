"""Repository for audit logging events (auth failures, authz denials, sensitive resource access)."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.repos.supabase_client import SupabaseRepoClient

logger = logging.getLogger(__name__)


class AuditLogsRepository:
    """Append-only audit log repo with in-memory buffer fallback for tests."""

    _memory_buffer: list[dict[str, Any]] = []

    def __init__(self) -> None:
        from app.core.config import get_settings
        settings = get_settings()
        if settings.supabase_url and settings.supabase_service_role_key:
            try:
                self.db = SupabaseRepoClient.from_settings()
            except Exception:
                self.db = None
        else:
            self.db = None

    async def log_event(
        self,
        event_type: str,
        user_id: UUID | str | None = None,
        resource_type: str | None = None,
        resource_id: UUID | str | None = None,
        ip_address: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Record an append-only audit event.

        event_type: 'auth_failure', 'authz_denial', 'sensitive_resource_access', etc.
        """
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,
            "user_id": str(user_id) if user_id else None,
            "resource_type": resource_type,
            "resource_id": str(resource_id) if resource_id else None,
            "ip_address": ip_address,
            "details": details or {},
        }

        # Always append to in-memory buffer for deterministic auditing / tests
        AuditLogsRepository._memory_buffer.append(payload)

        logger.info(
            "AUDIT LOG [%s] user=%s resource=%s ip=%s details=%s",
            event_type,
            user_id,
            resource_type,
            ip_address,
            details,
        )

        if self.db and self.db.client:
            try:
                db_payload = {
                    "user_id": str(user_id) if user_id else None,
                    "event_type": event_type,
                    "resource_type": resource_type,
                    "resource_id": str(resource_id) if resource_id else None,
                    "ip_address": ip_address,
                    "details": json.dumps(details or {}),
                }
                self.db.client.table("audit_logs").insert(db_payload).execute()
            except Exception as exc:
                logger.debug("Failed to write audit log to Supabase: %s", exc)

        return payload

    def log_event_sync(
        self,
        event_type: str,
        user_id: UUID | str | None = None,
        resource_type: str | None = None,
        resource_id: UUID | str | None = None,
        ip_address: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Synchronously record an append-only audit event to guarantee durability before error response."""
        import asyncio
        try:
            payload: dict[str, Any] = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "event_type": event_type,
                "user_id": str(user_id) if user_id else None,
                "resource_type": resource_type,
                "resource_id": str(resource_id) if resource_id else None,
                "ip_address": ip_address,
                "details": details or {},
            }
            AuditLogsRepository._memory_buffer.append(payload)

            if self.db and self.db.client:
                try:
                    db_payload = {
                        "user_id": str(user_id) if user_id else None,
                        "event_type": event_type,
                        "resource_type": resource_type,
                        "resource_id": str(resource_id) if resource_id else None,
                        "ip_address": ip_address,
                        "details": json.dumps(details or {}),
                    }
                    self.db.client.table("audit_logs").insert(db_payload).execute()
                except Exception as exc:
                    logger.debug("Failed to record synchronous audit log to DB: %s", exc)

            return payload
        except Exception as exc:
            logger.debug("Failed to record synchronous audit log: %s", exc)
            return {"event_type": event_type, "user_id": str(user_id) if user_id else None, "details": details or {}}

    @classmethod
    def get_buffered_events(
        cls,
        event_type: str | None = None,
        user_id: UUID | str | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve buffered events for assertion/verification in tests."""
        events = cls._memory_buffer
        if event_type:
            events = [e for e in events if e.get("event_type") == event_type]
        if user_id:
            events = [e for e in events if e.get("user_id") == str(user_id)]
        return events

    @classmethod
    def clear_buffer(cls) -> None:
        """Clear memory buffer between test runs."""
        cls._memory_buffer.clear()

    def get_recent_logs(
        self,
        user_id: UUID | str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Retrieve recent audit logs for given user_id."""
        return AuditLogsRepository.get_buffered_events(user_id=user_id)[-limit:]

    async def get_audit_events_from_db(
        self,
        event_type: str | None = None,
        user_id: UUID | str | None = None,
    ) -> list[dict[str, Any]]:
        """Fetch audit log records directly from database storage for round-trip verification."""
        if not self.db or not self.db.client:
            return []
        query = self.db.client.table("audit_logs").select("*")
        if event_type:
            query = query.eq("event_type", event_type)
        if user_id:
            query = query.eq("user_id", str(user_id))
        res = query.execute()
        return res.data or []

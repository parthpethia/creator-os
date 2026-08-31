"""Repository for the ``usage_logs`` table.

Lean logging for Brand Intelligence actions following the integration
pattern documented in migration 00002 §8.
"""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from app.repos.supabase_client import SupabaseRepoClient

_in_memory_usage_logs: list[dict[str, Any]] = []


class UsageLogsRepository:
    """Insert-only operations on ``usage_logs``."""

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    async def log_action(
        self,
        user_id: UUID,
        action: str,
        resource_type: str,
        resource_id: UUID | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Log a single usage action.

        Actions:
          - voice_embedding_generated
          - brand_voice_analyzed
        """
        payload: dict[str, Any] = {
            "user_id": str(user_id),
            "action": action,
            "resource_type": resource_type,
        }
        if resource_id is not None:
            payload["resource_id"] = str(resource_id)
        if metadata is not None:
            payload["metadata"] = json.dumps(metadata) if isinstance(metadata, dict) else str(metadata)

        _in_memory_usage_logs.append(payload)

        try:
            response = (
                self.db.client.table("usage_logs")
                .insert(payload)
                .execute()
            )
            self.db.ensure_data(response, "Failed to insert usage log")
        except Exception:
            # Best-effort logging — swallow exception so user requests never fail on telemetry write
            pass

    def get_recent_logs(self, user_id: UUID, limit: int = 50) -> list[dict[str, Any]]:
        """Retrieve recent logs for given user_id from in-memory fallback."""
        return [l for l in _in_memory_usage_logs if l.get("user_id") == str(user_id)][-limit:]

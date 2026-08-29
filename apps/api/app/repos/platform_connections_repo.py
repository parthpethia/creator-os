"""Repository for creator_platform_connections table."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.core.token_encryption import decrypt_token, encrypt_token
from app.repos.supabase_client import SupabaseRepoClient

logger = logging.getLogger(__name__)


class PlatformConnectionsRepository:
    """CRUD operations for creator_platform_connections with token encryption."""

    def __init__(self, client: SupabaseRepoClient | None = None) -> None:
        self._db: SupabaseRepoClient | None = client

    @property
    def db(self) -> SupabaseRepoClient:
        if self._db is None:
            self._db = SupabaseRepoClient.from_settings()
        return self._db

    async def save_connection(
        self,
        *,
        user_id: UUID,
        platform: str,
        access_token: str,
        refresh_token: str | None = None,
        token_expires_at: datetime | None = None,
        platform_user_id: str | None = None,
        scopes: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Save or update platform OAuth credentials with encrypted tokens."""
        self.db.ensure_user_row(user_id)

        encrypted_access = encrypt_token(access_token)
        encrypted_refresh = encrypt_token(refresh_token) if refresh_token else None

        payload = {
            "user_id": str(user_id),
            "platform": platform.lower(),
            "platform_user_id": platform_user_id,
            "encrypted_access_token": encrypted_access,
            "encrypted_refresh_token": encrypted_refresh,
            "token_expires_at": token_expires_at.isoformat() if token_expires_at else None,
            "scopes": scopes or [],
            "metadata": metadata or {},
        }

        response = (
            self.db.client.table("creator_platform_connections")
            .upsert(payload, on_conflict="user_id,platform")
            .execute()
        )
        rows = self.db.ensure_data(response, "Failed to save platform connection")
        return self._decrypt_row(rows[0])

    async def get_connection(self, user_id: UUID, platform: str) -> dict[str, Any] | None:
        """Fetch platform connection for a user and decrypt tokens."""
        try:
            response = (
                self.db.client.table("creator_platform_connections")
                .select("*")
                .eq("user_id", str(user_id))
                .eq("platform", platform.lower())
                .execute()
            )
            if response.data:
                return self._decrypt_row(response.data[0])
        except Exception as exc:
            logger.warning("Failed to fetch platform connection (%s, %s): %s", user_id, platform, exc)
        return None

    async def list_connections_by_user(self, user_id: UUID) -> list[dict[str, Any]]:
        """List all platform connections for a user without raw token secrets."""
        try:
            response = (
                self.db.client.table("creator_platform_connections")
                .select("id, user_id, platform, platform_user_id, token_expires_at, scopes, metadata, created_at, updated_at")
                .eq("user_id", str(user_id))
                .execute()
            )
            return response.data or []
        except Exception as exc:
            logger.warning("Failed to list platform connections for %s: %s", user_id, exc)
            return []

    async def list_all_active_connections(self) -> list[dict[str, Any]]:
        """Fetch all platform connections across system for background metrics polling."""
        try:
            response = (
                self.db.client.table("creator_platform_connections")
                .select("*")
                .execute()
            )
            if response.data:
                return [self._decrypt_row(row) for row in response.data]
        except Exception as exc:
            logger.warning("Failed to fetch all active platform connections: %s", exc)
        return []

    async def delete_connection(self, user_id: UUID, platform: str) -> bool:
        """Remove platform connection for a user."""
        try:
            self.db.client.table("creator_platform_connections").delete().eq(
                "user_id", str(user_id)
            ).eq("platform", platform.lower()).execute()
            return True
        except Exception as exc:
            logger.warning("Failed to delete connection (%s, %s): %s", user_id, platform, exc)
            return False

    def _decrypt_row(self, row: dict[str, Any]) -> dict[str, Any]:
        result = dict(row)
        if row.get("encrypted_access_token"):
            try:
                result["access_token"] = decrypt_token(row["encrypted_access_token"])
            except Exception:
                result["access_token"] = None
        if row.get("encrypted_refresh_token"):
            try:
                result["refresh_token"] = decrypt_token(row["encrypted_refresh_token"])
            except Exception:
                result["refresh_token"] = None
        return result

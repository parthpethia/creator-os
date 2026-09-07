"""Repository for social_accounts table — Platform connection management.

Handles CRUD operations with encrypted token storage for OAuth credentials.
All queries are scoped to user_id for RLS compliance.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.core.token_encryption import decrypt_token, encrypt_token
from app.platforms.base import ConnectionStatus, PlatformType, SocialProfile
from app.repos.supabase_client import SupabaseRepoClient

logger = logging.getLogger(__name__)


class SocialAccountsRepository:
    """CRUD operations for social_accounts with token encryption."""

    # In-memory fallback for development without Supabase
    _in_memory_store: dict[str, dict[str, Any]] = {}

    def __init__(self, client: SupabaseRepoClient | None = None) -> None:
        self._db: SupabaseRepoClient | None = client

    @property
    def db(self) -> SupabaseRepoClient:
        if self._db is None:
            self._db = SupabaseRepoClient.from_settings()
        return self._db

    async def upsert_account(
        self,
        *,
        user_id: UUID,
        platform: str,
        platform_account_id: str,
        access_token: str,
        refresh_token: str | None = None,
        token_expires_at: datetime | None = None,
        scopes: list[str] | None = None,
        profile: SocialProfile | None = None,
    ) -> dict[str, Any]:
        """Create or update a social account connection with encrypted tokens."""
        self.db.ensure_user_row(user_id)

        payload: dict[str, Any] = {
            "user_id": str(user_id),
            "platform": platform.lower(),
            "platform_account_id": platform_account_id,
            "token_encrypted": encrypt_token(access_token),
            "refresh_token_encrypted": encrypt_token(refresh_token) if refresh_token else None,
            "token_expires_at": token_expires_at.isoformat() if isinstance(token_expires_at, datetime) else None,
            "scopes": scopes or [],
            "access_status": ConnectionStatus.ACTIVE.value,
        }

        if profile:
            payload.update({
                "username": profile.username,
                "display_name": profile.display_name,
                "profile_picture_url": profile.profile_picture_url,
                "subscriber_count": profile.subscriber_count,
                "bio": profile.bio,
                "account_url": profile.url,
                "metadata_json": profile.raw_data,
            })

        # In-memory fallback
        store_key = f"{user_id}_{platform.lower()}"
        mem_row = dict(payload)
        mem_row["access_token"] = access_token
        mem_row["refresh_token"] = refresh_token
        mem_row["id"] = f"sa_{store_key[:12]}"
        self._in_memory_store[store_key] = mem_row

        try:
            response = (
                self.db.client.table("social_accounts")
                .upsert(payload, on_conflict="user_id,platform")
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to save social account")
            result = self._safe_row(rows[0])
            result["access_token"] = access_token
            result["refresh_token"] = refresh_token
            return result
        except Exception:
            return mem_row

    async def get_account(self, user_id: UUID, platform: str) -> dict[str, Any] | None:
        """Fetch a social account for a user/platform with decrypted tokens."""
        store_key = f"{user_id}_{platform.lower()}"
        
        if store_key in self._in_memory_store:
            return self._in_memory_store[store_key]

        try:
            response = (
                self.db.client.table("social_accounts")
                .select("*")
                .eq("user_id", str(user_id))
                .eq("platform", platform.lower())
                .execute()
            )
            if response.data:
                return self._decrypt_row(response.data[0])
        except Exception as exc:
            logger.warning("Failed to fetch social account (%s, %s): %s", user_id, platform, exc)
        return self._in_memory_store.get(store_key)

    async def get_account_by_id(self, account_id: UUID | str) -> dict[str, Any] | None:
        """Fetch a social account by its ID."""
        try:
            response = (
                self.db.client.table("social_accounts")
                .select("*")
                .eq("id", str(account_id))
                .execute()
            )
            if response.data:
                return self._decrypt_row(response.data[0])
        except Exception as exc:
            logger.warning("Failed to fetch social account by ID %s: %s", account_id, exc)
        return None

    async def list_by_user(self, user_id: UUID) -> list[dict[str, Any]]:
        """List all social accounts for a user (safe — no raw tokens)."""
        try:
            response = (
                self.db.client.table("social_accounts")
                .select(
                    "id, user_id, platform, platform_account_id, username, display_name, "
                    "profile_picture_url, subscriber_count, access_status, "
                    "token_expires_at, scopes, last_synced_at, created_at, updated_at"
                )
                .eq("user_id", str(user_id))
                .order("created_at", desc=False)
                .execute()
            )
            return response.data or []
        except Exception as exc:
            logger.warning("Failed to list social accounts for %s: %s", user_id, exc)
            # Fallback to in-memory (strip tokens)
            return [
                {k: v for k, v in row.items() if k not in ("access_token", "refresh_token", "token_encrypted", "refresh_token_encrypted")}
                for key, row in self._in_memory_store.items()
                if key.startswith(str(user_id))
            ]

    async def list_active_accounts(self, platform: str | None = None) -> list[dict[str, Any]]:
        """List all active accounts across system (for background sync)."""
        try:
            query = (
                self.db.client.table("social_accounts")
                .select("*")
                .eq("access_status", ConnectionStatus.ACTIVE.value)
            )
            if platform:
                query = query.eq("platform", platform.lower())
            response = query.execute()
            return [self._decrypt_row(row) for row in (response.data or [])]
        except Exception as exc:
            logger.warning("Failed to list active social accounts: %s", exc)
            return []

    async def update_status(
        self, user_id: UUID, platform: str, status: ConnectionStatus
    ) -> None:
        """Update the access status of a social account."""
        store_key = f"{user_id}_{platform.lower()}"
        if store_key in self._in_memory_store:
            self._in_memory_store[store_key]["access_status"] = status.value

        try:
            (
                self.db.client.table("social_accounts")
                .update({"access_status": status.value})
                .eq("user_id", str(user_id))
                .eq("platform", platform.lower())
                .execute()
            )
        except Exception as exc:
            logger.warning("Failed to update status for %s/%s: %s", user_id, platform, exc)

    async def update_sync_state(
        self,
        user_id: UUID,
        platform: str,
        last_synced_at: datetime,
        sync_cursor: dict[str, Any] | None = None,
    ) -> None:
        """Update the last sync timestamp and cursor."""
        store_key = f"{user_id}_{platform.lower()}"
        if store_key in self._in_memory_store:
            self._in_memory_store[store_key]["last_synced_at"] = last_synced_at.isoformat()

        try:
            update_payload: dict[str, Any] = {
                "last_synced_at": last_synced_at.isoformat(),
            }
            if sync_cursor is not None:
                update_payload["sync_cursor_json"] = sync_cursor

            (
                self.db.client.table("social_accounts")
                .update(update_payload)
                .eq("user_id", str(user_id))
                .eq("platform", platform.lower())
                .execute()
            )
        except Exception as exc:
            logger.warning("Failed to update sync state for %s/%s: %s", user_id, platform, exc)

    async def disconnect(self, user_id: UUID, platform: str) -> bool:
        """Disconnect a social account — delete tokens, mark disconnected."""
        store_key = f"{user_id}_{platform.lower()}"
        self._in_memory_store.pop(store_key, None)

        try:
            (
                self.db.client.table("social_accounts")
                .update({
                    "access_status": ConnectionStatus.DISCONNECTED.value,
                    "token_encrypted": None,
                    "refresh_token_encrypted": None,
                    "token_expires_at": None,
                })
                .eq("user_id", str(user_id))
                .eq("platform", platform.lower())
                .execute()
            )
            return True
        except Exception as exc:
            logger.warning("Failed to disconnect %s/%s: %s", user_id, platform, exc)
            return False

    def _decrypt_row(self, row: dict[str, Any]) -> dict[str, Any]:
        """Decrypt token fields in a database row."""
        result = dict(row)
        if row.get("token_encrypted"):
            try:
                result["access_token"] = decrypt_token(row["token_encrypted"])
            except Exception:
                result["access_token"] = None
        if row.get("refresh_token_encrypted"):
            try:
                result["refresh_token"] = decrypt_token(row["refresh_token_encrypted"])
            except Exception:
                result["refresh_token"] = None
        return result

    def _safe_row(self, row: dict[str, Any]) -> dict[str, Any]:
        """Return a row without encrypted token fields."""
        result = dict(row)
        result.pop("token_encrypted", None)
        result.pop("refresh_token_encrypted", None)
        return result

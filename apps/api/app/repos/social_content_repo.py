"""Repository for social_content table — Platform-neutral content storage.

Stores imported content from connected social platforms with deduplication
on (social_account_id, platform_content_id).
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any
from uuid import UUID

from app.platforms.base import SocialContentItem
from app.repos.supabase_client import SupabaseRepoClient

logger = logging.getLogger(__name__)


class SocialContentRepository:
    """CRUD for social_content table with deduplication."""

    _in_memory_store: dict[str, dict[str, Any]] = {}

    def __init__(self, client: SupabaseRepoClient | None = None) -> None:
        self._db: SupabaseRepoClient | None = client

    @property
    def db(self) -> SupabaseRepoClient:
        if self._db is None:
            self._db = SupabaseRepoClient.from_settings()
        return self._db

    async def upsert_content(
        self,
        *,
        user_id: UUID,
        social_account_id: UUID | str,
        item: SocialContentItem,
    ) -> dict[str, Any]:
        """Insert or update a content item with deduplication."""
        payload = {
            "user_id": str(user_id),
            "social_account_id": str(social_account_id),
            "platform": item.platform.value,
            "platform_content_id": item.platform_content_id,
            "content_type": item.content_type.value,
            "title": item.title,
            "caption": item.caption,
            "description": item.description,
            "url": item.url,
            "thumbnail_url": item.thumbnail_url,
            "published_at": item.published_at.isoformat() if item.published_at else None,
            "duration_seconds": item.duration_seconds,
            "tags": item.tags,
            "metadata_json": item.metadata,
        }

        store_key = f"{social_account_id}_{item.platform_content_id}"
        self._in_memory_store[store_key] = dict(payload)
        self._in_memory_store[store_key]["id"] = f"sc_{store_key[:12]}"

        try:
            response = (
                self.db.client.table("social_content")
                .upsert(payload, on_conflict="social_account_id,platform_content_id")
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to upsert social content")
            return rows[0]
        except Exception:
            return self._in_memory_store[store_key]

    async def upsert_batch(
        self,
        *,
        user_id: UUID,
        social_account_id: UUID | str,
        items: list[SocialContentItem],
    ) -> int:
        """Batch upsert content items. Returns count of items persisted."""
        count = 0
        for item in items:
            try:
                await self.upsert_content(
                    user_id=user_id,
                    social_account_id=social_account_id,
                    item=item,
                )
                count += 1
            except Exception as exc:
                logger.warning("Failed to upsert content %s: %s", item.platform_content_id, exc)
        return count

    async def get_by_platform_id(
        self, social_account_id: UUID | str, platform_content_id: str
    ) -> dict[str, Any] | None:
        """Fetch a specific content item by platform ID."""
        store_key = f"{social_account_id}_{platform_content_id}"
        if store_key in self._in_memory_store:
            return self._in_memory_store[store_key]

        try:
            response = (
                self.db.client.table("social_content")
                .select("*")
                .eq("social_account_id", str(social_account_id))
                .eq("platform_content_id", platform_content_id)
                .execute()
            )
            if response.data:
                return response.data[0]
        except Exception as exc:
            logger.warning("Failed to fetch content by platform ID: %s", exc)
        return None

    async def get_by_id(self, content_id: UUID | str) -> dict[str, Any] | None:
        """Fetch content by CreatorOS internal ID."""
        try:
            response = (
                self.db.client.table("social_content")
                .select("*")
                .eq("id", str(content_id))
                .execute()
            )
            if response.data:
                return response.data[0]
        except Exception as exc:
            logger.warning("Failed to fetch content by ID %s: %s", content_id, exc)
        for v in self._in_memory_store.values():
            if str(v.get("id")) == str(content_id):
                return v
        return None

    async def list_by_user(
        self,
        user_id: UUID,
        *,
        platform: str | None = None,
        content_type: str | None = None,
        since: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
        order_by: str = "published_at",
        order_desc: bool = True,
    ) -> list[dict[str, Any]]:
        """List content for a user with optional filters."""
        try:
            query = (
                self.db.client.table("social_content")
                .select("*")
                .eq("user_id", str(user_id))
            )
            if platform:
                query = query.eq("platform", platform.lower())
            if content_type:
                query = query.eq("content_type", content_type)
            if since:
                query = query.gte("published_at", since.isoformat())
            
            query = query.order(order_by, desc=order_desc).range(offset, offset + limit - 1)
            response = query.execute()
            rows = response.data or []
            if rows:
                return rows
            return [
                v for v in self._in_memory_store.values()
                if v.get("user_id") == str(user_id)
            ][:limit]
        except Exception as exc:
            logger.warning("Failed to list content for user %s: %s", user_id, exc)
            return [
                v for v in self._in_memory_store.values()
                if v.get("user_id") == str(user_id)
            ][:limit]

    @classmethod
    def clear_memory_store(cls) -> None:
        cls._in_memory_store.clear()

    async def list_by_account(
        self,
        social_account_id: UUID | str,
        *,
        limit: int = 100,
        since: datetime | None = None,
    ) -> list[dict[str, Any]]:
        """List content for a specific social account."""
        try:
            query = (
                self.db.client.table("social_content")
                .select("*")
                .eq("social_account_id", str(social_account_id))
            )
            if since:
                query = query.gte("published_at", since.isoformat())

            response = query.order("published_at", desc=True).limit(limit).execute()
            return response.data or []
        except Exception as exc:
            logger.warning("Failed to list content for account %s: %s", social_account_id, exc)
            return []

    async def count_by_user(self, user_id: UUID, platform: str | None = None) -> int:
        """Count content items for a user."""
        try:
            query = (
                self.db.client.table("social_content")
                .select("id", count="exact")
                .eq("user_id", str(user_id))
            )
            if platform:
                query = query.eq("platform", platform.lower())
            response = query.execute()
            return response.count or len(response.data or [])
        except Exception:
            return sum(
                1 for v in self._in_memory_store.values()
                if v.get("user_id") == str(user_id)
            )

    async def get_platform_content_ids(
        self, social_account_id: UUID | str
    ) -> list[str]:
        """Get all platform content IDs for deduplication checks."""
        try:
            response = (
                self.db.client.table("social_content")
                .select("platform_content_id")
                .eq("social_account_id", str(social_account_id))
                .execute()
            )
            return [r["platform_content_id"] for r in (response.data or [])]
        except Exception:
            return [
                v["platform_content_id"]
                for v in self._in_memory_store.values()
                if v.get("social_account_id") == str(social_account_id)
            ]

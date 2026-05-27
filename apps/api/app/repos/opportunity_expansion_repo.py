"""Repository for the trend_opportunity_expansions table.

Sprint 7 — Phase 3: Strategic Opportunity Expansion Engine persistence layer.

All writes use the service-role client (expansion pipeline runs server-side).
Reads respect RLS policies scoped to the authenticated user.
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from app.repos.supabase_client import SupabaseRepoClient

logger = logging.getLogger(__name__)

TABLE = "trend_opportunity_expansions"


class OpportunityExpansionRepository:
    """CRUD operations for trend_opportunity_expansions."""

    def __init__(self, client: SupabaseRepoClient | None = None) -> None:
        self.db = client or SupabaseRepoClient.from_settings()

    # ── Writes ────────────────────────────────────────────────────────────

    async def upsert_expansions(
        self,
        user_id: UUID,
        expansions: list[dict[str, Any]],
    ) -> int:
        """Insert or update opportunity expansions with dedup on (trend_match_id, angle_title).

        Returns the count of expansions successfully persisted.
        """
        if not expansions:
            return 0

        persisted = 0
        for expansion in expansions:
            try:
                expansion["user_id"] = str(user_id)
                response = (
                    self.db.client.table(TABLE)
                    .upsert(
                        expansion,
                        on_conflict="trend_match_id,angle_title",
                        ignore_duplicates=False,
                    )
                    .execute()
                )
                if response.data:
                    persisted += len(response.data)
            except Exception as exc:
                logger.warning(
                    "Failed to upsert opportunity expansion (user=%s, match=%s, angle=%s): %s",
                    user_id,
                    expansion.get("trend_match_id", "?"),
                    expansion.get("angle_title", "?")[:50],
                    exc,
                )
        return persisted

    # ── Reads ─────────────────────────────────────────────────────────────

    async def get_expansions_for_match(
        self,
        trend_match_id: str,
        user_id: UUID,
    ) -> list[dict[str, Any]]:
        """Retrieve all expansions for a specific trend match, scoped to user."""
        try:
            response = (
                self.db.client.table(TABLE)
                .select("*")
                .eq("trend_match_id", trend_match_id)
                .eq("user_id", str(user_id))
                .order("novelty_score", desc=True)
                .execute()
            )
            return response.data or []
        except Exception as exc:
            logger.error(
                "Failed to fetch expansions for match %s user %s: %s",
                trend_match_id, user_id, exc,
            )
            return []

    async def get_expansion_by_id(
        self,
        expansion_id: str,
        user_id: UUID,
    ) -> dict[str, Any] | None:
        """Retrieve a single expansion by ID, scoped to user."""
        try:
            response = (
                self.db.client.table(TABLE)
                .select("*")
                .eq("id", expansion_id)
                .eq("user_id", str(user_id))
                .limit(1)
                .execute()
            )
            if response.data:
                return response.data[0]
            return None
        except Exception as exc:
            logger.error(
                "Failed to fetch expansion %s for user %s: %s",
                expansion_id, user_id, exc,
            )
            return None

    async def delete_expansions_for_match(
        self,
        trend_match_id: str,
        user_id: UUID,
    ) -> int:
        """Remove all expansions for a specific trend match. Returns delete count."""
        try:
            response = (
                self.db.client.table(TABLE)
                .delete()
                .eq("trend_match_id", trend_match_id)
                .eq("user_id", str(user_id))
                .execute()
            )
            deleted = len(response.data) if response.data else 0
            if deleted > 0:
                logger.info(
                    "Deleted %d expansions for match %s user %s",
                    deleted, trend_match_id, user_id,
                )
            return deleted
        except Exception as exc:
            logger.warning(
                "Failed to delete expansions for match %s user %s: %s",
                trend_match_id, user_id, exc,
            )
            return 0

    async def count_expansions_for_user(self, user_id: UUID) -> int:
        """Count total active expansions for a user."""
        try:
            response = (
                self.db.client.table(TABLE)
                .select("id", count="exact")
                .eq("user_id", str(user_id))
                .execute()
            )
            return response.count or 0
        except Exception as exc:
            logger.error(
                "Failed to count expansions for user %s: %s", user_id, exc,
            )
            return 0

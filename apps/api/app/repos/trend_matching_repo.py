"""Repository for the trend_creator_matches table.

Sprint 7 — Phase 2: Trend-to-Creator Intelligence Matching persistence layer.

All writes use the service-role client (matching pipeline runs server-side).
Reads respect RLS policies scoped to the authenticated user.
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from app.repos.supabase_client import SupabaseRepoClient

logger = logging.getLogger(__name__)


class TrendMatchingRepository:
    """CRUD operations for trend_creator_matches."""

    def __init__(self, client: SupabaseRepoClient | None = None) -> None:
        self.db = client or SupabaseRepoClient.from_settings()

    # ── Writes ────────────────────────────────────────────────────────────

    async def upsert_matches(
        self,
        user_id: UUID,
        matches: list[dict[str, Any]],
    ) -> int:
        """Insert or update creator-trend matches with dedup on (user_id, trend_signal_id).

        Returns the count of matches successfully persisted.
        """
        if not matches:
            return 0

        persisted = 0
        for match in matches:
            try:
                # Ensure user_id is set correctly
                match["user_id"] = str(user_id)
                response = (
                    self.db.client.table("trend_creator_matches")
                    .upsert(
                        match,
                        on_conflict="user_id,trend_signal_id",
                        ignore_duplicates=False,
                    )
                    .execute()
                )
                if response.data:
                    persisted += len(response.data)
            except Exception as exc:
                logger.warning(
                    "Failed to upsert trend match (user=%s, trend=%s): %s",
                    user_id,
                    match.get("trend_signal_id", "?"),
                    exc,
                )
        return persisted

    # ── Reads ─────────────────────────────────────────────────────────────

    async def get_matches_for_user(
        self,
        user_id: UUID,
        limit: int = 20,
        min_opportunity_score: float = 0.0,
    ) -> list[dict[str, Any]]:
        """Retrieve ranked trend matches for a specific creator."""
        try:
            query = (
                self.db.client.table("trend_creator_matches")
                .select("*")
                .eq("user_id", str(user_id))
                .gte("opportunity_score", min_opportunity_score)
                .order("opportunity_score", desc=True)
                .order("relevance_score", desc=True)
                .limit(limit)
            )
            response = query.execute()
            return response.data or []
        except Exception as exc:
            logger.error(
                "Failed to fetch trend matches for user %s: %s", user_id, exc
            )
            return []

    async def get_match_by_id(
        self,
        match_id: str,
        user_id: UUID,
    ) -> dict[str, Any] | None:
        """Retrieve a single match by ID, scoped to user."""
        try:
            response = (
                self.db.client.table("trend_creator_matches")
                .select("*")
                .eq("id", match_id)
                .eq("user_id", str(user_id))
                .limit(1)
                .execute()
            )
            if response.data:
                return response.data[0]
            return None
        except Exception as exc:
            logger.error(
                "Failed to fetch trend match %s for user %s: %s",
                match_id,
                user_id,
                exc,
            )
            return None

    async def delete_stale_matches(
        self,
        user_id: UUID,
        keep_trend_ids: list[str],
    ) -> int:
        """Remove matches for trends no longer in the active set.

        Returns count of deleted rows.
        """
        if not keep_trend_ids:
            return 0

        try:
            # Delete matches where trend_signal_id is NOT in the keep list
            response = (
                self.db.client.table("trend_creator_matches")
                .delete()
                .eq("user_id", str(user_id))
                .not_.in_("trend_signal_id", keep_trend_ids)
                .execute()
            )
            deleted = len(response.data) if response.data else 0
            if deleted > 0:
                logger.info(
                    "Cleaned %d stale trend matches for user %s",
                    deleted,
                    user_id,
                )
            return deleted
        except Exception as exc:
            logger.warning(
                "Failed to clean stale matches for user %s: %s", user_id, exc
            )
            return 0

    async def count_matches_for_user(self, user_id: UUID) -> int:
        """Count active matches for a user."""
        try:
            response = (
                self.db.client.table("trend_creator_matches")
                .select("id", count="exact")
                .eq("user_id", str(user_id))
                .execute()
            )
            return response.count or 0
        except Exception as exc:
            logger.error(
                "Failed to count matches for user %s: %s", user_id, exc
            )
            return 0

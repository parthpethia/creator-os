"""Repository for the trend_signals and trend_ingestion_runs tables.

Sprint 7 — Phase 1: Trend Intelligence persistence layer.

All methods use the service-role client (ingestion runs server-side).
Read methods also work for authenticated users via RLS policies.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.repos.supabase_client import SupabaseRepoClient, RepositoryError

logger = logging.getLogger(__name__)


class TrendsRepository:
    """CRUD operations for trend intelligence tables."""

    def __init__(self, client: SupabaseRepoClient | None = None) -> None:
        self.db = client or SupabaseRepoClient.from_settings()

    # ── trend_signals ─────────────────────────────────────────────────────

    async def upsert_signals(self, signals: list[dict[str, Any]]) -> int:
        """Insert or update trend signals with deduplication on (source, url).

        Returns the count of signals successfully persisted.
        """
        if not signals:
            return 0

        persisted = 0
        for signal in signals:
            try:
                response = (
                    self.db.client.table("trend_signals")
                    .upsert(
                        signal,
                        on_conflict="source,url",
                        ignore_duplicates=False,
                    )
                    .execute()
                )
                if response.data:
                    persisted += len(response.data)
            except Exception as exc:
                # Partial ingestion: log and continue
                logger.warning(
                    "Failed to upsert trend signal (source=%s, topic=%s): %s",
                    signal.get("source", "?"),
                    signal.get("topic", "?"),
                    exc,
                )
        return persisted

    async def get_latest(
        self,
        limit: int = 20,
        niche: str | None = None,
        source: str | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve latest non-expired trend signals with optional filtering."""
        query = (
            self.db.client.table("trend_signals")
            .select("*")
            .order("trend_score", desc=True)
            .order("fetched_at", desc=True)
            .limit(limit)
        )

        if niche:
            query = query.eq("niche", niche)
        if source:
            query = query.eq("source", source)

        # Filter out expired signals
        now_iso = datetime.now(timezone.utc).isoformat()
        query = query.or_(f"expires_at.is.null,expires_at.gt.{now_iso}")

        try:
            response = query.execute()
            return response.data or []
        except Exception as exc:
            logger.error("Failed to fetch trend signals: %s", exc)
            return []

    async def count_active(self) -> int:
        """Count non-expired trend signals."""
        now_iso = datetime.now(timezone.utc).isoformat()
        try:
            response = (
                self.db.client.table("trend_signals")
                .select("id", count="exact")
                .or_(f"expires_at.is.null,expires_at.gt.{now_iso}")
                .execute()
            )
            return response.count or 0
        except Exception as exc:
            logger.error("Failed to count active trends: %s", exc)
            return 0

    async def get_freshest_signal_time(self) -> datetime | None:
        """Return the fetched_at of the most recent signal."""
        try:
            response = (
                self.db.client.table("trend_signals")
                .select("fetched_at")
                .order("fetched_at", desc=True)
                .limit(1)
                .execute()
            )
            if response.data:
                return datetime.fromisoformat(response.data[0]["fetched_at"])
            return None
        except Exception as exc:
            logger.error("Failed to get freshest signal time: %s", exc)
            return None

    # ── trend_ingestion_runs ──────────────────────────────────────────────

    async def create_ingestion_run(self, source: str) -> str:
        """Create a new ingestion run record and return its ID."""
        try:
            response = (
                self.db.client.table("trend_ingestion_runs")
                .insert({
                    "source": source,
                    "started_at": datetime.now(timezone.utc).isoformat(),
                })
                .execute()
            )
            if response.data:
                return response.data[0]["id"]
            raise RepositoryError("Failed to create ingestion run")
        except Exception as exc:
            logger.error("Failed to create ingestion run for %s: %s", source, exc)
            raise

    async def complete_ingestion_run(
        self,
        run_id: str,
        success: bool,
        signals_ingested: int = 0,
        error_message: str | None = None,
    ) -> None:
        """Mark an ingestion run as completed."""
        try:
            update_data: dict[str, Any] = {
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "success": success,
                "signals_ingested": signals_ingested,
            }
            if error_message:
                # Truncate error messages to avoid storing sensitive data
                update_data["error_message"] = error_message[:500]

            self.db.client.table("trend_ingestion_runs").update(
                update_data
            ).eq("id", run_id).execute()
        except Exception as exc:
            logger.error("Failed to complete ingestion run %s: %s", run_id, exc)

    async def get_latest_runs_by_source(self) -> list[dict[str, Any]]:
        """Get the most recent ingestion run per source for health reporting."""
        try:
            response = (
                self.db.client.table("trend_ingestion_runs")
                .select("*")
                .order("started_at", desc=True)
                .limit(50)
            ).execute()

            if not response.data:
                return []

            # Deduplicate: keep only the latest run per source
            latest_per_source: dict[str, dict[str, Any]] = {}
            for run in response.data:
                src = run["source"]
                if src not in latest_per_source:
                    latest_per_source[src] = run

            return list(latest_per_source.values())
        except Exception as exc:
            logger.error("Failed to fetch ingestion runs: %s", exc)
            return []

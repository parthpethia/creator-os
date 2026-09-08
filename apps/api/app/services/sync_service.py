"""Social platform sync service — Orchestrates content, metrics synchronization, and closed-loop learning.

Handles:
- Initial sync after account connection
- Incremental sync with cursors and timestamps
- Token refresh before sync
- Detailed sync observability (sync_id, timestamps, item counts, durations, status)
- Resilient per-item and batch error handling
- Triggering downstream evidence extraction and pattern learning loop
"""

from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from app.platforms import get_adapter, is_platform_available
from app.platforms.base import (
    ConnectionStatus,
    ContentMetrics,
    PlatformAuthError,
    PlatformRateLimitError,
    PlatformType,
    SocialContentItem,
)
from app.repos.content_performance_repo import ContentPerformanceRepository
from app.repos.social_accounts_repo import SocialAccountsRepository
from app.repos.social_content_repo import SocialContentRepository
from app.services.creator_learning_service import CreatorLearningService
from app.services.evidence_engine import EvidenceEngine

logger = logging.getLogger(__name__)


class SyncService:
    """Orchestrates social platform content and metrics synchronization with observable logging."""

    def __init__(
        self,
        accounts_repo: SocialAccountsRepository | None = None,
        content_repo: SocialContentRepository | None = None,
        performance_repo: ContentPerformanceRepository | None = None,
        evidence_engine: EvidenceEngine | None = None,
        learning_service: CreatorLearningService | None = None,
    ) -> None:
        self.accounts_repo = accounts_repo or SocialAccountsRepository()
        self.content_repo = content_repo or SocialContentRepository()
        self.performance_repo = performance_repo or ContentPerformanceRepository()
        self.evidence_engine = evidence_engine or EvidenceEngine()
        self.learning_service = learning_service or CreatorLearningService()

    async def sync_account(
        self,
        user_id: UUID,
        platform: str,
        *,
        force_full: bool = False,
    ) -> dict[str, Any]:
        """Synchronize content and metrics for a connected social account.

        Args:
            user_id: The CreatorOS user ID.
            platform: Platform identifier (youtube, instagram).
            force_full: If True, ignore last_synced_at and do a full sync.

        Returns:
            Dict with sync results: sync_id, content_synced, metrics_synced, errors, status, duration.
        """
        sync_id = f"sync_{uuid.uuid4().hex[:12]}"
        started_at = datetime.now(timezone.utc)
        start_time = time.monotonic()

        result: dict[str, Any] = {
            "sync_id": sync_id,
            "creator_id": str(user_id),
            "platform": platform,
            "started_at": started_at.isoformat(),
            "content_synced": 0,
            "metrics_synced": 0,
            "items_fetched": 0,
            "errors": [],
            "status": "success",
            "duration_seconds": 0.0,
        }

        # 1. Retrieve the account connection
        account = await self.accounts_repo.get_account(user_id, platform)
        if not account:
            result["status"] = "error"
            result["errors"].append(f"No {platform} account connected for creator {user_id}")
            result["duration_seconds"] = round(time.monotonic() - start_time, 2)
            return result

        if account.get("access_status") == ConnectionStatus.DISCONNECTED.value:
            result["status"] = "error"
            result["errors"].append(f"{platform} account is disconnected")
            result["duration_seconds"] = round(time.monotonic() - start_time, 2)
            return result

        access_token = account.get("access_token")
        refresh_token = account.get("refresh_token")
        if not access_token:
            result["status"] = "error"
            result["errors"].append("No access token available")
            result["duration_seconds"] = round(time.monotonic() - start_time, 2)
            return result

        # 2. Check and refresh token if approaching expiration
        token_expires = account.get("token_expires_at")
        if token_expires and refresh_token:
            try:
                expires_dt = datetime.fromisoformat(str(token_expires))
                if datetime.now(timezone.utc) + timedelta(minutes=10) >= expires_dt:
                    access_token = await self._refresh_token(user_id, platform, refresh_token)
            except PlatformAuthError as exc:
                if exc.reauth_required:
                    await self.accounts_repo.update_status(
                        user_id, platform, ConnectionStatus.REAUTH_REQUIRED,
                    )
                    result["status"] = "reauth_required"
                    result["errors"].append(str(exc))
                    result["duration_seconds"] = round(time.monotonic() - start_time, 2)
                    return result
                raise

        # 3. Retrieve platform adapter
        if not is_platform_available(platform):
            result["status"] = "error"
            result["errors"].append(f"No adapter available for {platform}")
            result["duration_seconds"] = round(time.monotonic() - start_time, 2)
            return result

        adapter = get_adapter(platform)
        account_id = account.get("id") or account.get("platform_account_id")

        # 4. Determine sync window & pagination cursor
        since = None
        cursor = None
        if not force_full:
            last_synced = account.get("last_synced_at")
            if last_synced:
                try:
                    since = datetime.fromisoformat(str(last_synced))
                except (ValueError, TypeError):
                    pass

            sync_cursor = account.get("sync_cursor_json")
            if sync_cursor and isinstance(sync_cursor, dict):
                cursor = sync_cursor.get("next_page_token")

        # 5. Fetch content with pagination and rate limit resilience
        try:
            all_content: list[SocialContentItem] = []
            next_cursor = cursor

            while True:
                items, next_cursor = await adapter.list_content(
                    access_token,
                    since=since,
                    cursor=next_cursor,
                    limit=50,
                )
                all_content.extend(items)
                result["items_fetched"] += len(items)

                if not next_cursor or len(all_content) >= 500:
                    # Safety boundary to respect platform rate limits
                    break

            # 6. Store content idempotently (upsert on unique platform content id)
            if all_content:
                stored = await self.content_repo.upsert_batch(
                    user_id=user_id,
                    social_account_id=account_id,
                    items=all_content,
                )
                result["content_synced"] = stored

        except PlatformRateLimitError as exc:
            result["errors"].append(f"Rate limited during content listing: {exc}")
            result["status"] = "partial"
        except PlatformAuthError as exc:
            if exc.reauth_required:
                await self.accounts_repo.update_status(
                    user_id, platform, ConnectionStatus.REAUTH_REQUIRED,
                )
                result["status"] = "reauth_required"
            result["errors"].append(str(exc))
            result["duration_seconds"] = round(time.monotonic() - start_time, 2)
            return result
        except Exception as exc:
            logger.exception("Content sync failed for %s/%s", user_id, platform)
            result["errors"].append(f"Content sync error: {exc}")

        # 7. Fetch metrics & insights for synced content
        try:
            content_rows = await self.content_repo.list_by_account(
                account_id, limit=200,
            )

            if content_rows:
                # Creator-specific baseline for relative performance scoring
                baseline = await self.performance_repo.get_creator_baseline(user_id, platform=platform)

                platform_ids = [c["platform_content_id"] for c in content_rows]
                content_id_map = {c["platform_content_id"]: c["id"] for c in content_rows}

                # Fetch analytics in batches (respecting Meta Graph API limits)
                for i in range(0, len(platform_ids), 25):
                    batch = platform_ids[i:i + 25]
                    try:
                        metrics_list = await adapter.get_analytics(access_token, batch)

                        for metrics in metrics_list:
                            internal_id = content_id_map.get(metrics.platform_content_id)
                            if internal_id:
                                await self.performance_repo.create_snapshot(
                                    user_id=user_id,
                                    social_content_id=internal_id,
                                    platform=platform,
                                    metrics=metrics,
                                    baseline=baseline,
                                )
                                result["metrics_synced"] += 1
                    except PlatformRateLimitError:
                        result["errors"].append(f"Rate limited during analytics batch {i // 25}")
                        break
                    except Exception as exc:
                        result["errors"].append(f"Analytics batch error: {exc}")

        except Exception as exc:
            logger.exception("Metrics sync failed for %s/%s", user_id, platform)
            result["errors"].append(f"Metrics sync error: {exc}")

        # 8. Update sync state in repository
        now_dt = datetime.now(timezone.utc)
        completed_duration = round(time.monotonic() - start_time, 2)
        result["duration_seconds"] = completed_duration

        sync_log_meta = {
            "sync_id": sync_id,
            "started_at": started_at.isoformat(),
            "completed_at": now_dt.isoformat(),
            "duration_seconds": completed_duration,
            "items_fetched": result["items_fetched"],
            "content_synced": result["content_synced"],
            "metrics_synced": result["metrics_synced"],
            "status": result["status"],
            "errors": result["errors"],
        }

        await self.accounts_repo.update_sync_state(
            user_id,
            platform,
            last_synced_at=now_dt,
            sync_cursor={"next_page_token": next_cursor} if next_cursor else None,
        )

        # 9. Trigger closed-loop intelligence pipeline (Evidence Extraction + Pattern Learning)
        try:
            await self.evidence_engine.generate_and_persist_evidence_for_user(user_id)
            await self.learning_service.run_learning_loop(user_id)
        except Exception as learn_exc:
            logger.warning("Downstream intelligence update error for %s/%s: %s", user_id, platform, learn_exc)

        if result["errors"] and result["status"] == "success":
            result["status"] = "partial"

        logger.info(
            "Sync [%s] complete for %s/%s in %.2fs: %d content, %d metrics, %d errors",
            sync_id, user_id, platform, completed_duration,
            result["content_synced"], result["metrics_synced"], len(result["errors"]),
        )

        return result

    async def sync_all_active(self, platform: str | None = None) -> dict[str, Any]:
        """Sync all active accounts (for scheduled background sync cron)."""
        accounts = await self.accounts_repo.list_active_accounts(platform=platform)

        total_result = {
            "accounts_processed": 0,
            "total_content_synced": 0,
            "total_metrics_synced": 0,
            "errors": [],
        }

        for account in accounts:
            try:
                user_id = UUID(account["user_id"])
                plat = account["platform"]

                result = await self.sync_account(user_id, plat)

                total_result["accounts_processed"] += 1
                total_result["total_content_synced"] += result.get("content_synced", 0)
                total_result["total_metrics_synced"] += result.get("metrics_synced", 0)
                if result.get("errors"):
                    total_result["errors"].extend(result["errors"])

            except Exception as exc:
                logger.warning("Error syncing account %s: %s", account.get("id"), exc)
                total_result["errors"].append(f"Account {account.get('id')}: {exc}")

        return total_result

    async def _refresh_token(
        self, user_id: UUID, platform: str, refresh_token: str
    ) -> str:
        """Refresh an expired token and update storage."""
        adapter = get_adapter(platform)
        result = await adapter.refresh_token(refresh_token)

        # Update stored token with encryption
        await self.accounts_repo.upsert_account(
            user_id=user_id,
            platform=platform,
            platform_account_id="",  # Won't change on refresh
            access_token=result.access_token,
            refresh_token=result.refresh_token or refresh_token,
            token_expires_at=result.expires_at,
        )

        logger.info("Refreshed %s token for user %s", platform, user_id)
        return result.access_token

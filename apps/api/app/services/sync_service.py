"""Social platform sync service — Orchestrates content and metrics synchronization.

Handles:
- Initial sync after account connection
- Incremental sync with cursors and timestamps
- Token refresh before sync
- Error handling with status updates
"""

from __future__ import annotations

import logging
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

logger = logging.getLogger(__name__)


class SyncService:
    """Orchestrates social platform content and metrics synchronization."""

    def __init__(
        self,
        accounts_repo: SocialAccountsRepository | None = None,
        content_repo: SocialContentRepository | None = None,
        performance_repo: ContentPerformanceRepository | None = None,
    ) -> None:
        self.accounts_repo = accounts_repo or SocialAccountsRepository()
        self.content_repo = content_repo or SocialContentRepository()
        self.performance_repo = performance_repo or ContentPerformanceRepository()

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
            Dict with sync results: content_synced, metrics_synced, errors.
        """
        result = {
            "platform": platform,
            "content_synced": 0,
            "metrics_synced": 0,
            "errors": [],
            "status": "success",
        }

        # 1. Get the account
        account = await self.accounts_repo.get_account(user_id, platform)
        if not account:
            result["status"] = "error"
            result["errors"].append(f"No {platform} account connected")
            return result

        if account.get("access_status") == ConnectionStatus.DISCONNECTED.value:
            result["status"] = "error"
            result["errors"].append(f"{platform} account is disconnected")
            return result

        access_token = account.get("access_token")
        refresh_token = account.get("refresh_token")
        if not access_token:
            result["status"] = "error"
            result["errors"].append("No access token available")
            return result

        # 2. Check if token needs refresh
        token_expires = account.get("token_expires_at")
        if token_expires and refresh_token:
            try:
                expires_dt = datetime.fromisoformat(str(token_expires))
                if datetime.now(timezone.utc) + timedelta(minutes=5) >= expires_dt:
                    access_token = await self._refresh_token(user_id, platform, refresh_token)
            except PlatformAuthError as exc:
                if exc.reauth_required:
                    await self.accounts_repo.update_status(
                        user_id, platform, ConnectionStatus.REAUTH_REQUIRED,
                    )
                    result["status"] = "reauth_required"
                    result["errors"].append(str(exc))
                    return result
                raise

        # 3. Get the platform adapter
        if not is_platform_available(platform):
            result["status"] = "error"
            result["errors"].append(f"No adapter available for {platform}")
            return result

        adapter = get_adapter(platform)
        account_id = account.get("id") or account.get("platform_account_id")

        # 4. Determine sync window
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

        # 5. Fetch content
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

                if not next_cursor or len(all_content) >= 500:
                    # Safety cap to prevent runaway sync
                    break

            # 6. Store content
            if all_content:
                stored = await self.content_repo.upsert_batch(
                    user_id=user_id,
                    social_account_id=account_id,
                    items=all_content,
                )
                result["content_synced"] = stored

        except PlatformRateLimitError as exc:
            result["errors"].append(f"Rate limited: {exc}")
            result["status"] = "partial"
        except PlatformAuthError as exc:
            if exc.reauth_required:
                await self.accounts_repo.update_status(
                    user_id, platform, ConnectionStatus.REAUTH_REQUIRED,
                )
                result["status"] = "reauth_required"
            result["errors"].append(str(exc))
            return result
        except Exception as exc:
            logger.exception("Content sync failed for %s/%s", user_id, platform)
            result["errors"].append(f"Content sync error: {exc}")

        # 7. Fetch metrics for synced content
        try:
            content_rows = await self.content_repo.list_by_account(
                account_id, limit=200,
            )
            
            if content_rows:
                # Get creator baseline for scoring
                baseline = await self.performance_repo.get_creator_baseline(user_id, platform=platform)

                # Group content IDs for batch analytics fetch
                platform_ids = [c["platform_content_id"] for c in content_rows]
                content_id_map = {c["platform_content_id"]: c["id"] for c in content_rows}

                # Fetch analytics in batches
                for i in range(0, len(platform_ids), 50):
                    batch = platform_ids[i:i + 50]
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
                        result["errors"].append(f"Rate limited during analytics batch {i // 50}")
                        break
                    except Exception as exc:
                        result["errors"].append(f"Analytics batch error: {exc}")

        except Exception as exc:
            logger.exception("Metrics sync failed for %s/%s", user_id, platform)
            result["errors"].append(f"Metrics sync error: {exc}")

        # 8. Update sync state
        await self.accounts_repo.update_sync_state(
            user_id,
            platform,
            last_synced_at=datetime.now(timezone.utc),
            sync_cursor={"next_page_token": next_cursor} if next_cursor else None,
        )

        if result["errors"] and result["status"] == "success":
            result["status"] = "partial"

        logger.info(
            "Sync complete for %s/%s: %d content, %d metrics, %d errors",
            user_id, platform,
            result["content_synced"], result["metrics_synced"], len(result["errors"]),
        )

        return result

    async def sync_all_active(self, platform: str | None = None) -> dict[str, Any]:
        """Sync all active accounts (for scheduled background sync).
        
        Returns aggregate sync results.
        """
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
        
        # Update stored token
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

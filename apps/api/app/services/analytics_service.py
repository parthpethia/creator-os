"""Analytics service — Business logic for the analytics dashboard.

Provides overview aggregation, trend calculation, content ranking,
and performance comparison against creator baselines.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from app.repos.content_performance_repo import ContentPerformanceRepository
from app.repos.social_accounts_repo import SocialAccountsRepository
from app.repos.social_content_repo import SocialContentRepository

logger = logging.getLogger(__name__)


class AnalyticsService:
    """Analytics business logic for dashboard and API."""

    def __init__(
        self,
        accounts_repo: SocialAccountsRepository | None = None,
        content_repo: SocialContentRepository | None = None,
        performance_repo: ContentPerformanceRepository | None = None,
    ) -> None:
        self.accounts_repo = accounts_repo or SocialAccountsRepository()
        self.content_repo = content_repo or SocialContentRepository()
        self.performance_repo = performance_repo or ContentPerformanceRepository()

    async def get_overview(
        self,
        user_id: UUID,
        *,
        platform: str | None = None,
        days: int = 30,
    ) -> dict[str, Any]:
        """Get aggregated analytics overview for the dashboard."""
        overview = await self.performance_repo.get_overview_metrics(
            user_id, platform=platform, days=days,
        )

        # Get comparison with previous period
        previous = await self.performance_repo.get_overview_metrics(
            user_id, platform=platform, days=days * 2,
        )

        # Calculate period-over-period changes
        changes: dict[str, float | None] = {}
        if previous["content_count"] > overview["content_count"]:
            prev_views = previous["total_views"] - overview["total_views"]
            if prev_views > 0:
                changes["views_change_pct"] = round(
                    ((overview["total_views"] - prev_views) / prev_views) * 100, 1
                )
            prev_eng = previous.get("avg_engagement_rate")
            curr_eng = overview.get("avg_engagement_rate")
            if prev_eng and curr_eng:
                changes["engagement_change_pct"] = round(
                    ((curr_eng - prev_eng) / prev_eng) * 100, 1
                )

        # Get connected accounts for context
        accounts = await self.accounts_repo.list_by_user(user_id)
        
        return {
            **overview,
            "changes": changes,
            "connected_platforms": [a["platform"] for a in accounts],
            "has_data": overview["content_count"] > 0,
        }

    async def get_content_list(
        self,
        user_id: UUID,
        *,
        platform: str | None = None,
        content_type: str | None = None,
        sort_by: str = "published_at",
        sort_desc: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Get paginated content list with performance data."""
        content = await self.content_repo.list_by_user(
            user_id,
            platform=platform,
            content_type=content_type,
            limit=limit,
            offset=offset,
            order_by="published_at",
            order_desc=sort_desc,
        )

        # Enrich with latest performance metrics
        enriched = []
        for item in content:
            snapshots = await self.performance_repo.get_snapshots_for_content(
                item["id"], limit=1,
            )
            latest = snapshots[0] if snapshots else {}

            enriched.append({
                **item,
                "performance": {
                    "views": latest.get("views"),
                    "likes": latest.get("likes"),
                    "comments": latest.get("comments"),
                    "shares": latest.get("shares"),
                    "saves": latest.get("saves"),
                    "engagement_rate": latest.get("engagement_rate"),
                    "avg_view_percentage": latest.get("avg_view_percentage"),
                    "performance_score": latest.get("performance_score"),
                    "snapshot_at": latest.get("snapshot_at"),
                },
            })

        total = await self.content_repo.count_by_user(user_id, platform=platform)

        return {
            "items": enriched,
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    async def get_content_detail(
        self,
        user_id: UUID,
        content_id: str,
    ) -> dict[str, Any] | None:
        """Get detailed content view with full metrics timeline."""
        content = await self.content_repo.get_by_id(content_id)
        if not content or content.get("user_id") != str(user_id):
            return None

        # Get all performance snapshots (timeline)
        snapshots = await self.performance_repo.get_snapshots_for_content(
            content_id, limit=100,
        )

        # Get creator baseline for comparison
        baseline = await self.performance_repo.get_creator_baseline(
            user_id, platform=content.get("platform"),
        )

        # Calculate performance vs baseline
        latest = snapshots[0] if snapshots else {}
        comparison = {}
        if baseline and latest:
            median_views = baseline.get("median_views", 0)
            current_views = latest.get("views", 0)
            if median_views and current_views:
                comparison["views_vs_median"] = round(current_views / median_views, 2)
            
            median_score = baseline.get("median_performance_score", 0)
            current_score = latest.get("performance_score", 0)
            if median_score and current_score:
                comparison["score_vs_median"] = round(current_score / median_score, 2)

        return {
            "content": content,
            "latest_metrics": latest,
            "timeline": snapshots,
            "baseline": baseline,
            "comparison": comparison,
        }

    async def get_trends(
        self,
        user_id: UUID,
        *,
        platform: str | None = None,
        days: int = 30,
        granularity: str = "day",
    ) -> dict[str, Any]:
        """Get performance trends over time for chart rendering."""
        snapshots = await self.performance_repo.get_latest_snapshots(
            user_id, platform=platform, limit=500,
        )

        # Group by date
        since = datetime.now(timezone.utc) - timedelta(days=days)
        daily_data: dict[str, dict[str, Any]] = {}

        for snap in snapshots:
            snap_at = snap.get("snapshot_at", "")
            if not snap_at:
                continue
            try:
                dt = datetime.fromisoformat(str(snap_at))
                if dt < since:
                    continue
                date_key = dt.strftime("%Y-%m-%d")
            except (ValueError, TypeError):
                continue

            if date_key not in daily_data:
                daily_data[date_key] = {
                    "date": date_key,
                    "views": 0,
                    "likes": 0,
                    "comments": 0,
                    "engagement_rates": [],
                    "content_count": 0,
                }

            entry = daily_data[date_key]
            entry["views"] += snap.get("views") or 0
            entry["likes"] += snap.get("likes") or 0
            entry["comments"] += snap.get("comments") or 0
            entry["content_count"] += 1
            if snap.get("engagement_rate") is not None:
                entry["engagement_rates"].append(snap["engagement_rate"])

        # Calculate averages and sort
        trend_data = []
        for date_key in sorted(daily_data.keys()):
            entry = daily_data[date_key]
            rates = entry.pop("engagement_rates", [])
            entry["avg_engagement_rate"] = round(sum(rates) / len(rates), 2) if rates else None
            trend_data.append(entry)

        return {
            "trends": trend_data,
            "period_days": days,
            "granularity": granularity,
        }

    async def get_top_content(
        self,
        user_id: UUID,
        *,
        platform: str | None = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        """Get top and worst performing content."""
        top = await self.performance_repo.get_top_content(
            user_id, platform=platform, metric="performance_score", limit=limit,
        )
        worst = await self.performance_repo.get_top_content(
            user_id, platform=platform, metric="performance_score", limit=limit, ascending=True,
        )

        return {
            "top_performing": top,
            "worst_performing": worst,
        }

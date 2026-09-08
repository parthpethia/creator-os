"""Repository for content_performance_snapshots — Time-series metrics storage.

Handles performance metric storage, aggregation, and trend queries for
the analytics dashboard and AI analysis.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from app.platforms.base import ContentMetrics
from app.repos.supabase_client import SupabaseRepoClient

logger = logging.getLogger(__name__)

# Performance scoring weights (v1)
SCORE_WEIGHTS_V1 = {
    "views": 0.20,
    "engagement_rate": 0.25,
    "avg_view_percentage": 0.20,
    "watch_time": 0.15,
    "follower_conversion": 0.10,
    "impressions_ctr": 0.10,
}


def _calculate_engagement_rate(
    views: int | None,
    likes: int | None,
    comments: int | None,
    shares: int | None,
    saves: int | None,
) -> float | None:
    """Calculate engagement rate: (likes + comments + shares + saves) / views."""
    if not views or views == 0:
        return None
    total = sum(x for x in [likes, comments, shares, saves] if x is not None)
    if total == 0 and all(x is None for x in [likes, comments, shares, saves]):
        return None
    return round((total / views) * 100, 2)


def _calculate_performance_score(
    views: int | None,
    engagement_rate: float | None,
    avg_view_pct: float | None,
    watch_time: float | None,
    followers_gained: int | None,
    followers_lost: int | None,
    impressions: int | None,
    ctr: float | None,
    baseline: dict[str, float] | None = None,
) -> tuple[float | None, dict[str, Any]]:
    """Calculate transparent performance score (0-100) with component breakdown.
    
    Returns (score, components_dict).
    """
    components: dict[str, Any] = {}
    total = 0.0
    weight_sum = 0.0

    # Views component (normalized against baseline or absolute scale)
    if views is not None:
        baseline_views = (baseline or {}).get("median_views", 5000)
        views_ratio = min(views / max(baseline_views, 1), 5.0)  # Cap at 5x baseline
        views_score = min(100, views_ratio * 20)
        components["views"] = {"raw": views, "score": round(views_score, 1), "weight": SCORE_WEIGHTS_V1["views"]}
        total += views_score * SCORE_WEIGHTS_V1["views"]
        weight_sum += SCORE_WEIGHTS_V1["views"]

    # Engagement rate component
    if engagement_rate is not None:
        eng_score = min(100, engagement_rate * 10)  # 10% engagement = 100 score
        components["engagement_rate"] = {"raw": engagement_rate, "score": round(eng_score, 1), "weight": SCORE_WEIGHTS_V1["engagement_rate"]}
        total += eng_score * SCORE_WEIGHTS_V1["engagement_rate"]
        weight_sum += SCORE_WEIGHTS_V1["engagement_rate"]

    # Watch time / retention
    if avg_view_pct is not None:
        retention_score = min(100, avg_view_pct * 1.5)  # 66% avg = 100 score
        components["avg_view_percentage"] = {"raw": avg_view_pct, "score": round(retention_score, 1), "weight": SCORE_WEIGHTS_V1["avg_view_percentage"]}
        total += retention_score * SCORE_WEIGHTS_V1["avg_view_percentage"]
        weight_sum += SCORE_WEIGHTS_V1["avg_view_percentage"]

    if watch_time is not None:
        baseline_wt = (baseline or {}).get("median_watch_time", 60000)
        wt_ratio = min(watch_time / max(baseline_wt, 1), 5.0)
        wt_score = min(100, wt_ratio * 20)
        components["watch_time"] = {"raw": watch_time, "score": round(wt_score, 1), "weight": SCORE_WEIGHTS_V1["watch_time"]}
        total += wt_score * SCORE_WEIGHTS_V1["watch_time"]
        weight_sum += SCORE_WEIGHTS_V1["watch_time"]

    # Follower conversion
    if followers_gained is not None:
        net_followers = followers_gained - (followers_lost or 0)
        fc_score = min(100, max(0, net_followers * 2))  # 50 net = 100 score
        components["follower_conversion"] = {"raw": net_followers, "score": round(fc_score, 1), "weight": SCORE_WEIGHTS_V1["follower_conversion"]}
        total += fc_score * SCORE_WEIGHTS_V1["follower_conversion"]
        weight_sum += SCORE_WEIGHTS_V1["follower_conversion"]

    # CTR
    if ctr is not None:
        ctr_score = min(100, ctr * 10)  # 10% CTR = 100 score
        components["impressions_ctr"] = {"raw": ctr, "score": round(ctr_score, 1), "weight": SCORE_WEIGHTS_V1["impressions_ctr"]}
        total += ctr_score * SCORE_WEIGHTS_V1["impressions_ctr"]
        weight_sum += SCORE_WEIGHTS_V1["impressions_ctr"]

    if weight_sum == 0:
        return None, components

    # Normalize to available weights
    final_score = round(total / weight_sum, 1)
    return final_score, components


class ContentPerformanceRepository:
    """Repository for content_performance_snapshots and creator_performance_insights."""

    _in_memory_snapshots: list[dict[str, Any]] = []
    _in_memory_insights: list[dict[str, Any]] = []

    def __init__(self, client: SupabaseRepoClient | None = None) -> None:
        self._db: SupabaseRepoClient | None = client

    @property
    def db(self) -> SupabaseRepoClient:
        if self._db is None:
            self._db = SupabaseRepoClient.from_settings()
        return self._db

    async def create_snapshot(
        self,
        *,
        user_id: UUID,
        social_content_id: UUID | str,
        platform: str,
        metrics: ContentMetrics,
        snapshot_type: str = "sync",
        baseline: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        """Store a performance metrics snapshot with computed scores."""
        engagement_rate = _calculate_engagement_rate(
            metrics.views, metrics.likes, metrics.comments, metrics.shares, metrics.saves,
        )
        score, score_components = _calculate_performance_score(
            views=metrics.views,
            engagement_rate=engagement_rate,
            avg_view_pct=metrics.avg_view_percentage,
            watch_time=metrics.watch_time_seconds,
            followers_gained=metrics.followers_gained,
            followers_lost=metrics.followers_lost,
            impressions=metrics.impressions,
            ctr=metrics.click_through_rate,
            baseline=baseline,
        )

        payload = {
            "user_id": str(user_id),
            "social_content_id": str(social_content_id),
            "platform": platform.lower(),
            "snapshot_type": snapshot_type,
            "snapshot_at": metrics.snapshot_at.isoformat(),
            "views": metrics.views,
            "likes": metrics.likes,
            "comments": metrics.comments,
            "shares": metrics.shares,
            "saves": metrics.saves,
            "watch_time_seconds": metrics.watch_time_seconds,
            "avg_view_duration_seconds": metrics.avg_view_duration_seconds,
            "avg_view_percentage": metrics.avg_view_percentage,
            "reach": metrics.reach,
            "impressions": metrics.impressions,
            "click_through_rate": metrics.click_through_rate,
            "followers_gained": metrics.followers_gained,
            "followers_lost": metrics.followers_lost,
            "engagement_rate": engagement_rate,
            "performance_score": score,
            "score_version": "v1",
            "score_components_json": score_components,
            "raw_metrics_json": metrics.raw_metrics,
        }

        self._in_memory_snapshots.append(payload)

        try:
            response = (
                self.db.client.table("content_performance_snapshots")
                .insert(payload)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to create performance snapshot")
            return rows[0]
        except Exception:
            return payload

    async def get_latest_snapshots(
        self,
        user_id: UUID,
        *,
        platform: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Get latest snapshot per content item for a user."""
        try:
            query = (
                self.db.client.table("content_performance_snapshots")
                .select("*")
                .eq("user_id", str(user_id))
            )
            if platform:
                query = query.eq("platform", platform.lower())

            response = query.order("snapshot_at", desc=True).limit(limit).execute()
            rows = response.data or []
            if rows:
                return rows
            return [s for s in self._in_memory_snapshots if s.get("user_id") == str(user_id)][:limit]
        except Exception as exc:
            logger.warning("Failed to get latest snapshots for %s: %s", user_id, exc)
            return [s for s in self._in_memory_snapshots if s.get("user_id") == str(user_id)][:limit]

    async def get_snapshots_for_content(
        self,
        social_content_id: UUID | str,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Get all snapshots for a specific content item (timeline)."""
        try:
            response = (
                self.db.client.table("content_performance_snapshots")
                .select("*")
                .eq("social_content_id", str(social_content_id))
                .order("snapshot_at", desc=True)
                .limit(limit)
                .execute()
            )
            rows = response.data or []
            if rows:
                return rows
            return [s for s in self._in_memory_snapshots if s.get("social_content_id") == str(social_content_id)][:limit]
        except Exception as exc:
            logger.warning("Failed to get snapshots for content %s: %s", social_content_id, exc)
            return [s for s in self._in_memory_snapshots if s.get("social_content_id") == str(social_content_id)][:limit]

    async def get_overview_metrics(
        self,
        user_id: UUID,
        *,
        platform: str | None = None,
        days: int = 30,
    ) -> dict[str, Any]:
        """Aggregate overview metrics for the analytics dashboard."""
        since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        
        try:
            query = (
                self.db.client.table("content_performance_snapshots")
                .select("views, reach, impressions, likes, comments, shares, saves, engagement_rate, performance_score, followers_gained, followers_lost")
                .eq("user_id", str(user_id))
                .gte("snapshot_at", since)
            )
            if platform:
                query = query.eq("platform", platform.lower())

            response = query.execute()
            rows = response.data or []

            if not rows:
                return self._empty_overview()

            total_views = sum(r.get("views") or 0 for r in rows)
            total_reach = sum(r.get("reach") or 0 for r in rows)
            total_impressions = sum(r.get("impressions") or 0 for r in rows)
            total_likes = sum(r.get("likes") or 0 for r in rows)
            total_comments = sum(r.get("comments") or 0 for r in rows)
            total_shares = sum(r.get("shares") or 0 for r in rows)
            total_saves = sum(r.get("saves") or 0 for r in rows)
            total_followers_gained = sum(r.get("followers_gained") or 0 for r in rows)
            total_followers_lost = sum(r.get("followers_lost") or 0 for r in rows)

            eng_rates = [r["engagement_rate"] for r in rows if r.get("engagement_rate") is not None]
            perf_scores = [r["performance_score"] for r in rows if r.get("performance_score") is not None]

            return {
                "total_views": total_views,
                "total_reach": total_reach,
                "total_impressions": total_impressions,
                "total_likes": total_likes,
                "total_comments": total_comments,
                "total_shares": total_shares,
                "total_saves": total_saves,
                "avg_engagement_rate": round(sum(eng_rates) / len(eng_rates), 2) if eng_rates else None,
                "avg_performance_score": round(sum(perf_scores) / len(perf_scores), 1) if perf_scores else None,
                "net_followers": total_followers_gained - total_followers_lost,
                "content_count": len(rows),
                "avg_views_per_content": round(total_views / len(rows)) if rows else 0,
                "avg_reach_per_content": round(total_reach / len(rows)) if rows else 0,
                "period_days": days,
            }
        except Exception as exc:
            logger.warning("Failed to get overview metrics for %s: %s", user_id, exc)
            return self._empty_overview()

    async def get_top_content(
        self,
        user_id: UUID,
        *,
        platform: str | None = None,
        metric: str = "performance_score",
        limit: int = 10,
        ascending: bool = False,
    ) -> list[dict[str, Any]]:
        """Get top (or worst) performing content by any metric."""
        try:
            query = (
                self.db.client.table("content_performance_snapshots")
                .select("*, social_content!inner(id, title, caption, url, thumbnail_url, content_type, published_at, platform)")
                .eq("user_id", str(user_id))
            )
            if platform:
                query = query.eq("platform", platform.lower())

            # Filter out null values for the sorting metric
            query = query.not_.is_(metric, "null")
            response = query.order(metric, desc=not ascending).limit(limit).execute()
            return response.data or []
        except Exception as exc:
            logger.warning("Failed to get top content for %s: %s", user_id, exc)
            return []

    async def get_creator_baseline(
        self,
        user_id: UUID,
        *,
        platform: str | None = None,
    ) -> dict[str, float]:
        """Calculate the creator's baseline metrics (medians) for comparison."""
        try:
            query = (
                self.db.client.table("content_performance_snapshots")
                .select("views, reach, impressions, shares, saves, engagement_rate, avg_view_percentage, watch_time_seconds, performance_score")
                .eq("user_id", str(user_id))
            )
            if platform:
                query = query.eq("platform", platform.lower())
            
            response = query.order("snapshot_at", desc=True).limit(100).execute()
            rows = response.data or []
            
            if not rows:
                rows = [s for s in self._in_memory_snapshots if s.get("user_id") == str(user_id)]
                if platform:
                    rows = [r for r in rows if r.get("platform") == platform.lower()]

            if not rows:
                return {}

            def _median(values: list[float]) -> float:
                if not values:
                    return 0.0
                sorted_v = sorted(values)
                n = len(sorted_v)
                if n % 2 == 0:
                    return (sorted_v[n // 2 - 1] + sorted_v[n // 2]) / 2
                return sorted_v[n // 2]

            views_list = [r["views"] for r in rows if r.get("views") is not None]
            reach_list = [r["reach"] for r in rows if r.get("reach") is not None]
            impressions_list = [r["impressions"] for r in rows if r.get("impressions") is not None]
            shares_list = [r["shares"] for r in rows if r.get("shares") is not None]
            saves_list = [r["saves"] for r in rows if r.get("saves") is not None]
            eng_list = [r["engagement_rate"] for r in rows if r.get("engagement_rate") is not None]
            retention_list = [r["avg_view_percentage"] for r in rows if r.get("avg_view_percentage") is not None]
            wt_list = [r["watch_time_seconds"] for r in rows if r.get("watch_time_seconds") is not None]
            score_list = [r["performance_score"] for r in rows if r.get("performance_score") is not None]

            return {
                "median_views": _median(views_list),
                "median_reach": _median(reach_list),
                "median_impressions": _median(impressions_list),
                "median_shares": _median(shares_list),
                "median_saves": _median(saves_list),
                "median_engagement_rate": _median(eng_list),
                "median_retention": _median(retention_list),
                "median_watch_time": _median(wt_list),
                "median_performance_score": _median(score_list),
                "sample_size": len(rows),
            }
        except Exception as exc:
            logger.warning("Failed to calculate baseline for %s: %s", user_id, exc)
            mem_rows = [s for s in self._in_memory_snapshots if s.get("user_id") == str(user_id)]
            if platform:
                mem_rows = [r for r in mem_rows if r.get("platform") == platform.lower()]
            if not mem_rows:
                return {}
            def _median(values: list[float]) -> float:
                if not values:
                    return 0.0
                sorted_v = sorted(values)
                n = len(sorted_v)
                if n % 2 == 0:
                    return (sorted_v[n // 2 - 1] + sorted_v[n // 2]) / 2
                return sorted_v[n // 2]
            return {
                "median_views": _median([r["views"] for r in mem_rows if r.get("views") is not None]),
                "median_reach": _median([r["reach"] for r in mem_rows if r.get("reach") is not None]),
                "median_impressions": _median([r["impressions"] for r in mem_rows if r.get("impressions") is not None]),
                "median_shares": _median([r["shares"] for r in mem_rows if r.get("shares") is not None]),
                "median_saves": _median([r["saves"] for r in mem_rows if r.get("saves") is not None]),
                "median_engagement_rate": _median([r["engagement_rate"] for r in mem_rows if r.get("engagement_rate") is not None]),
                "median_retention": _median([r["avg_view_percentage"] for r in mem_rows if r.get("avg_view_percentage") is not None]),
                "median_watch_time": _median([r["watch_time_seconds"] for r in mem_rows if r.get("watch_time_seconds") is not None]),
                "median_performance_score": _median([r["performance_score"] for r in mem_rows if r.get("performance_score") is not None]),
                "sample_size": len(mem_rows),
            }

    # --- Insights ---

    async def create_insight(
        self,
        *,
        user_id: UUID,
        insight_type: str,
        title: str,
        observation: str | None = None,
        evidence: str | None = None,
        interpretation: str | None = None,
        recommendation: str | None = None,
        confidence: float | None = None,
        evidence_content_ids: list[str] | None = None,
        evidence_snapshot_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Store an AI-generated performance insight."""
        payload = {
            "user_id": str(user_id),
            "insight_type": insight_type,
            "title": title,
            "observation": observation,
            "evidence": evidence,
            "interpretation": interpretation,
            "recommendation": recommendation,
            "confidence": confidence,
            "evidence_content_ids": evidence_content_ids or [],
            "evidence_snapshot_ids": evidence_snapshot_ids or [],
            "status": "pending",
        }

        self._in_memory_insights.append(payload)

        try:
            response = (
                self.db.client.table("creator_performance_insights")
                .insert(payload)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to create insight")
            return rows[0]
        except Exception:
            return payload

    async def list_insights(
        self,
        user_id: UUID,
        *,
        status: str | None = None,
        insight_type: str | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """List performance insights for a user."""
        try:
            query = (
                self.db.client.table("creator_performance_insights")
                .select("*")
                .eq("user_id", str(user_id))
            )
            if status:
                query = query.eq("status", status)
            if insight_type:
                query = query.eq("insight_type", insight_type)

            response = query.order("created_at", desc=True).limit(limit).execute()
            return response.data or []
        except Exception as exc:
            logger.warning("Failed to list insights for %s: %s", user_id, exc)
            return [i for i in self._in_memory_insights if i.get("user_id") == str(user_id)][:limit]

    async def update_insight_status(
        self,
        insight_id: UUID | str,
        status: str,
    ) -> None:
        """Update insight status (applied/dismissed)."""
        try:
            update: dict[str, Any] = {"status": status}
            if status == "applied":
                update["applied_at"] = datetime.now(timezone.utc).isoformat()
            (
                self.db.client.table("creator_performance_insights")
                .update(update)
                .eq("id", str(insight_id))
                .execute()
            )
        except Exception as exc:
            logger.warning("Failed to update insight %s status: %s", insight_id, exc)

    def _empty_overview(self) -> dict[str, Any]:
        return {
            "total_views": 0,
            "total_reach": 0,
            "total_impressions": 0,
            "total_likes": 0,
            "total_comments": 0,
            "total_shares": 0,
            "total_saves": 0,
            "avg_engagement_rate": None,
            "avg_performance_score": None,
            "net_followers": 0,
            "content_count": 0,
            "avg_views_per_content": 0,
            "avg_reach_per_content": 0,
            "period_days": 0,
        }

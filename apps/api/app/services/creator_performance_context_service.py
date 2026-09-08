"""Creator Performance Context Service — Structured context for AI consumption.

Provides curated, relevant performance data for AI services (Ideas, Scripts,
DNA) without dumping the entire analytics history into prompts.
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from app.repos.content_performance_repo import ContentPerformanceRepository
from app.repos.social_content_repo import SocialContentRepository

logger = logging.getLogger(__name__)


class CreatorPerformanceContextService:
    """Retrieves structured performance context for AI prompt enrichment.
    
    Instead of raw analytics data, this service provides interpretive
    summaries that AI services can use to generate personalized content.
    """

    def __init__(
        self,
        content_repo: SocialContentRepository | None = None,
        performance_repo: ContentPerformanceRepository | None = None,
    ) -> None:
        self.content_repo = content_repo or SocialContentRepository()
        self.performance_repo = performance_repo or ContentPerformanceRepository()

    async def get_full_context(
        self,
        user_id: UUID,
        *,
        platform: str | None = None,
    ) -> dict[str, Any]:
        """Get comprehensive performance context for AI services.
        
        Returns a structured dict safe for prompt injection.
        """
        baseline = await self.get_creator_baseline(user_id, platform=platform)
        top = await self.get_top_content(user_id, platform=platform, limit=5)
        hooks = await self.get_winning_hooks(user_id, platform=platform)
        topics = await self.get_winning_topics(user_id, platform=platform)
        formats = await self.get_winning_formats(user_id, platform=platform)
        recent = await self.get_recent_performance(user_id, platform=platform)

        return {
            "has_performance_data": baseline.get("sample_size", 0) > 0,
            "baseline": baseline,
            "top_content": top,
            "winning_hooks": hooks,
            "winning_topics": topics,
            "winning_formats": formats,
            "recent_performance": recent,
        }

    async def get_creator_baseline(
        self,
        user_id: UUID,
        *,
        platform: str | None = None,
    ) -> dict[str, Any]:
        """Get the creator's performance baseline (medians)."""
        return await self.performance_repo.get_creator_baseline(user_id, platform=platform)

    async def get_top_content(
        self,
        user_id: UUID,
        *,
        platform: str | None = None,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """Get the creator's top performing content with key details."""
        top_snapshots = await self.performance_repo.get_top_content(
            user_id, platform=platform, limit=limit,
        )

        results = []
        for snap in top_snapshots:
            content = snap.get("social_content", {})
            results.append({
                "title": content.get("title") or (content.get("caption") or "")[:80],
                "content_type": content.get("content_type"),
                "platform": content.get("platform"),
                "views": snap.get("views"),
                "reach": snap.get("reach"),
                "saves": snap.get("saves"),
                "shares": snap.get("shares"),
                "engagement_rate": snap.get("engagement_rate"),
                "performance_score": snap.get("performance_score"),
                "published_at": content.get("published_at"),
            })

        return results

    async def get_winning_hooks(
        self,
        user_id: UUID,
        *,
        platform: str | None = None,
    ) -> list[str]:
        """Extract the opening patterns from top-performing content.
        
        Returns first ~50 chars of title/caption from top content.
        """
        top = await self.get_top_content(user_id, platform=platform, limit=10)
        hooks = []
        for item in top:
            title = item.get("title", "")
            if title:
                # Extract the "hook" — first sentence or ~50 chars
                hook = title.split(".")[0].split("!")[0].split("?")[0]
                if hook and len(hook) > 10:
                    hooks.append(hook.strip())
        return hooks[:5]

    async def get_winning_topics(
        self,
        user_id: UUID,
        *,
        platform: str | None = None,
    ) -> list[dict[str, Any]]:
        """Identify topics that perform above the creator's baseline."""
        top = await self.get_top_content(user_id, platform=platform, limit=20)
        baseline = await self.get_creator_baseline(user_id, platform=platform)
        
        median_score = baseline.get("median_performance_score", 0)
        
        # Simple keyword extraction from titles
        topic_scores: dict[str, list[float]] = {}
        for item in top:
            title = (item.get("title") or "").lower()
            score = item.get("performance_score") or 0
            
            # Simple word-based topic extraction
            words = [w for w in title.split() if len(w) > 3]
            for word in words:
                if word not in topic_scores:
                    topic_scores[word] = []
                topic_scores[word].append(score)

        winning_topics = []
        for topic, scores in sorted(
            topic_scores.items(),
            key=lambda x: sum(x[1]) / len(x[1]) if x[1] else 0,
            reverse=True,
        ):
            if len(scores) >= 2:  # Need at least 2 occurrences
                avg = sum(scores) / len(scores)
                if median_score > 0:
                    vs_median = round(avg / median_score, 2)
                else:
                    vs_median = 0
                winning_topics.append({
                    "topic": topic,
                    "avg_score": round(avg, 1),
                    "occurrences": len(scores),
                    "vs_median": vs_median,
                })

        return winning_topics[:5]

    async def get_winning_formats(
        self,
        user_id: UUID,
        *,
        platform: str | None = None,
    ) -> list[dict[str, Any]]:
        """Identify content formats that perform best for this creator."""
        snapshots = await self.performance_repo.get_latest_snapshots(
            user_id, platform=platform, limit=200,
        )

        format_stats: dict[str, list[float]] = {}
        for snap in snapshots:
            content = snap.get("social_content", {})
            content_type = content.get("content_type") if isinstance(content, dict) else None
            score = snap.get("performance_score")
            
            if content_type and score is not None:
                if content_type not in format_stats:
                    format_stats[content_type] = []
                format_stats[content_type].append(score)

        results = []
        for fmt, scores in sorted(
            format_stats.items(),
            key=lambda x: sum(x[1]) / len(x[1]) if x[1] else 0,
            reverse=True,
        ):
            results.append({
                "format": fmt,
                "avg_score": round(sum(scores) / len(scores), 1) if scores else 0,
                "count": len(scores),
            })

        return results

    async def get_recent_performance(
        self,
        user_id: UUID,
        *,
        platform: str | None = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        """Get summary of recent performance for context."""
        snapshots = await self.performance_repo.get_latest_snapshots(
            user_id, platform=platform, limit=limit,
        )

        if not snapshots:
            return {"has_data": False}

        views = [s.get("views", 0) for s in snapshots if s.get("views") is not None]
        scores = [s.get("performance_score", 0) for s in snapshots if s.get("performance_score") is not None]

        return {
            "has_data": True,
            "recent_content_count": len(snapshots),
            "avg_recent_views": round(sum(views) / len(views)) if views else 0,
            "avg_recent_score": round(sum(scores) / len(scores), 1) if scores else 0,
            "best_recent_views": max(views) if views else 0,
            "worst_recent_views": min(views) if views else 0,
        }

    def format_for_prompt(self, context: dict[str, Any]) -> str:
        """Format performance context as a structured string for AI prompts.
        
        This method creates a concise, interpretive summary rather than
        dumping raw data into the prompt.
        """
        if not context.get("has_performance_data"):
            return "No performance data available yet. Generate content based on Creator DNA only."

        lines = ["## Creator Performance Context"]

        baseline = context.get("baseline", {})
        if baseline:
            lines.append(f"\n### Baseline ({baseline.get('sample_size', 0)} content items)")
            if baseline.get("median_reach"):
                lines.append(f"- Median reach: {baseline.get('median_reach', 0):,.0f}")
            lines.append(f"- Median views: {baseline.get('median_views', 'N/A'):,.0f}")
            lines.append(f"- Median engagement rate: {baseline.get('median_engagement_rate', 'N/A')}%")
            if baseline.get("median_saves"):
                lines.append(f"- Median saves: {baseline.get('median_saves', 0):,.0f}")
            if baseline.get("median_retention"):
                lines.append(f"- Median retention: {baseline['median_retention']:.1f}%")

        hooks = context.get("winning_hooks", [])
        if hooks:
            lines.append("\n### Strongest Hook Patterns")
            for h in hooks[:3]:
                lines.append(f"- \"{h}\"")

        topics = context.get("winning_topics", [])
        if topics:
            lines.append("\n### Winning Topics")
            for t in topics[:3]:
                lines.append(f"- {t['topic']} ({t['vs_median']}× median, {t['occurrences']} uses)")

        formats = context.get("winning_formats", [])
        if formats:
            lines.append("\n### Best Formats")
            for f in formats[:3]:
                lines.append(f"- {f['format']}: avg score {f['avg_score']} ({f['count']} items)")

        recent = context.get("recent_performance", {})
        if recent.get("has_data"):
            lines.append("\n### Recent Performance")
            lines.append(f"- Avg views: {recent.get('avg_recent_views', 0):,.0f}")
            lines.append(f"- Best: {recent.get('best_recent_views', 0):,.0f}")
            lines.append(f"- Avg score: {recent.get('avg_recent_score', 0)}")

        return "\n".join(lines)

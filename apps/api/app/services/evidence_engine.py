"""Deterministic Evidence Engine — Canonical CreatorOS metrics, baselines, and feature extraction.

Computes creator-relative baselines, extracts structured features, and generates
traceable, persisted evidence records without LLM hallucination.
"""

from __future__ import annotations

import logging
import re
from typing import Any
from uuid import UUID

from app.repos.content_performance_repo import ContentPerformanceRepository
from app.repos.evidence_repo import EvidenceRepository
from app.repos.social_content_repo import SocialContentRepository

logger = logging.getLogger(__name__)


class EvidenceEngine:
    """Deterministic evidence extraction and baseline comparison."""

    def __init__(
        self,
        content_repo: SocialContentRepository | None = None,
        performance_repo: ContentPerformanceRepository | None = None,
        evidence_repo: EvidenceRepository | None = None,
    ) -> None:
        self.content_repo = content_repo or SocialContentRepository()
        self.performance_repo = performance_repo or ContentPerformanceRepository()
        self.evidence_repo = evidence_repo or EvidenceRepository()

    @staticmethod
    def extract_features(title: str = "", caption: str = "", duration_seconds: int | None = None, content_type: str = "video") -> dict[str, Any]:
        """Extract structured features deterministically from content metadata."""
        text = f"{title} {caption}".strip()
        lower_text = text.lower()

        # Hook classification
        hook_type = "STATEMENT"
        if any(phrase in lower_text for phrase in ["how i ", "how we ", "i tried", "when i started", "the day i", "my journey", "from 0 to"]):
            hook_type = "STORY"
        elif any(phrase in lower_text for phrase in ["stop doing", "why nobody tells you", "biggest lie", "you are wrong", "don't make this", "stop wasting"]):
            hook_type = "CONTRARIAN"
        elif any(phrase in lower_text for phrase in ["the problem with", "struggling to", "why your", "never make this", "biggest mistake"]):
            hook_type = "PROBLEM"
        elif any(phrase in lower_text for phrase in ["this one trick", "secret to", "what happens when", "nobody knows", "secret hack"]):
            hook_type = "CURIOSITY_GAP"
        elif re.search(r"^(why|how|what if|is this|are you|can you|should you|who|which)\b", lower_text) or "?" in title:
            hook_type = "QUESTION"
        elif re.search(r"\b(\d+[\%kmb]?|\$\d+)\b", lower_text):
            hook_type = "STATISTIC"

        # Format classification
        is_short = (
            (duration_seconds is not None and duration_seconds <= 60)
            or content_type.lower() in ["short", "reel", "tiktok"]
        )
        format_type = "short-form" if is_short else "long-form"

        # Duration bucket
        duration_bucket = "unknown"
        if duration_seconds is not None:
            if duration_seconds < 30:
                duration_bucket = "<30s"
            elif duration_seconds <= 45:
                duration_bucket = "30-45s"
            elif duration_seconds <= 60:
                duration_bucket = "45-60s"
            elif duration_seconds <= 90:
                duration_bucket = "60-90s"
            else:
                duration_bucket = ">90s"

        # Extract primary topic keyword
        words = re.findall(r"[a-z]{4,}", lower_text)
        stopwords = {
            "this", "that", "with", "from", "your", "what", "when", "make", "just",
            "have", "more", "like", "will", "some", "about", "into", "over", "after",
            "then", "them", "these", "video", "shorts", "reels", "youtube", "tiktok",
            "most", "their", "there", "were", "been", "doing", "fail", "year", "first",
            "here", "part", "stop", "never", "always", "every", "going", "could", "should"
        }
        topic_candidates = [w for w in words if w not in stopwords]
        primary_topic = topic_candidates[0] if topic_candidates else "general"

        return {
            "hook_type": hook_type,
            "format": format_type,
            "duration_bucket": duration_bucket,
            "topic": primary_topic,
        }

    async def compute_baselines(self, user_id: UUID, platform: str | None = None) -> dict[str, Any]:
        """Calculate creator baselines using medians."""
        return await self.performance_repo.get_creator_baseline(user_id, platform=platform)

    def evaluate_snapshot(
        self,
        snapshot: dict[str, Any],
        baseline: dict[str, Any],
        content: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Compare a snapshot against the baseline and produce evidence records."""
        evidence_items: list[dict[str, Any]] = []
        user_id = snapshot.get("user_id") or content.get("user_id")
        content_id = str(content.get("id") or snapshot.get("social_content_id"))
        platform = snapshot.get("platform") or content.get("platform", "all")

        features = self.extract_features(
            title=content.get("title") or "",
            caption=content.get("caption") or "",
            duration_seconds=content.get("duration_seconds"),
            content_type=content.get("content_type") or "video",
        )

        # 1. Views comparison
        views = snapshot.get("views")
        baseline_views = baseline.get("median_views", 0.0)
        if views is not None and baseline_views > 0:
            rel_delta = (views - baseline_views) / baseline_views
            evidence_items.append({
                "user_id": user_id,
                "source_type": "CONTENT",
                "source_id": content_id,
                "metric": "views",
                "metric_value": float(views),
                "baseline_value": float(baseline_views),
                "comparison_value": float(views / baseline_views),
                "relative_delta": round(float(rel_delta), 4),
                "observation_count": 1,
                "platform": platform,
                "metadata": {
                    "features": features,
                    "title": content.get("title") or content.get("caption", "")[:60],
                    "ratio": round(float(views / baseline_views), 2),
                },
            })

        # 2. Retention comparison (avg_view_percentage)
        retention = snapshot.get("avg_view_percentage")
        baseline_retention = baseline.get("median_retention", 0.0)
        if retention is not None and baseline_retention > 0:
            rel_delta = (retention - baseline_retention) / baseline_retention
            evidence_items.append({
                "user_id": user_id,
                "source_type": "CONTENT",
                "source_id": content_id,
                "metric": "retention",
                "metric_value": float(retention),
                "baseline_value": float(baseline_retention),
                "comparison_value": round(float(retention - baseline_retention), 2),  # percentage points
                "relative_delta": round(float(rel_delta), 4),
                "observation_count": 1,
                "platform": platform,
                "metadata": {
                    "features": features,
                    "title": content.get("title") or content.get("caption", "")[:60],
                    "point_difference": round(float(retention - baseline_retention), 1),
                },
            })

        # 3. Engagement rate comparison
        engagement = snapshot.get("engagement_rate")
        baseline_eng = baseline.get("median_engagement_rate", 0.0)
        if engagement is not None and baseline_eng > 0:
            rel_delta = (engagement - baseline_eng) / baseline_eng
            evidence_items.append({
                "user_id": user_id,
                "source_type": "CONTENT",
                "source_id": content_id,
                "metric": "engagement",
                "metric_value": float(engagement),
                "baseline_value": float(baseline_eng),
                "comparison_value": round(float(engagement / baseline_eng), 2),
                "relative_delta": round(float(rel_delta), 4),
                "observation_count": 1,
                "platform": platform,
                "metadata": {
                    "features": features,
                    "title": content.get("title") or content.get("caption", "")[:60],
                },
            })

        return evidence_items

    async def generate_and_persist_evidence_for_user(self, user_id: UUID) -> list[dict[str, Any]]:
        """Evaluate all recent content against creator baselines and persist evidence."""
        baseline = await self.compute_baselines(user_id)
        if not baseline or baseline.get("sample_size", 0) == 0:
            return []

        snapshots = await self.performance_repo.get_latest_snapshots(user_id, limit=200)
        content_items = await self.content_repo.list_by_user(user_id, limit=200)
        content_map = {str(c.get("id")): c for c in content_items}

        all_evidence: list[dict[str, Any]] = []
        for snap in snapshots:
            c_id = str(snap.get("social_content_id"))
            content = content_map.get(c_id, snap.get("social_content", {}))
            if not content:
                content = {"id": c_id, "title": "Untitled", "platform": snap.get("platform", "all")}
            items = self.evaluate_snapshot(snapshot=snap, baseline=baseline, content=content)
            all_evidence.extend(items)

        if all_evidence:
            await self.evidence_repo.bulk_create(user_id=user_id, evidence_list=all_evidence)

        return all_evidence

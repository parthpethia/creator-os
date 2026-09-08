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
    def extract_features(
        title: str = "",
        caption: str = "",
        duration_seconds: int | None = None,
        content_type: str = "video",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Extract structured features deterministically from content metadata."""
        text = f"{title} {caption}".strip()
        lower_text = text.lower()
        meta = metadata or {}

        # 1. Deterministic Hook Classification (covers Instagram creator taxonomy)
        hook_type = "STATEMENT"
        if not lower_text.startswith("how to") and not re.search(r"^how (i|we)\b", lower_text) and (re.search(r"^(why|how|what if|is this|are you|can you|should you|who|which|did you know|have you ever)\b", lower_text) or "?" in title or (caption and "?" in caption[:60])):
            hook_type = "QUESTION"
        elif any(phrase in lower_text for phrase in [
            "stop doing", "why nobody tells you", "biggest lie", "you are wrong",
            "don't make this", "stop wasting", "the truth about", "most people fail",
            "unpopular opinion", "nobody is talking about", "waste of time", "is dead", "overrated",
        ]) or re.search(r"\bstop [a-z]+ing\b", lower_text):
            hook_type = "CONTRARIAN"
        elif any(phrase in lower_text for phrase in [
            "this one trick", "secret to", "what happens when", "nobody knows",
            "secret hack", "hidden feature", "the cheat code", "the glitch",
            "secret truth", "nobody talks about", "the real reason",
        ]) or re.search(r"\b(the secret|nobody talks about|what nobody tells|behind closed doors)\b", lower_text):
            hook_type = "CURIOSITY_GAP"
        elif any(phrase in lower_text for phrase in [
            "how to", "step by step", "tutorial", "guide to", "how i built",
            "how anyone can", "a simple guide", "crash course",
        ]):
            hook_type = "HOW_TO"
        elif re.search(r"\b(top \d+|\d+ ways|\d+ tools|\d+ tips|\d+ apps|\d+ mistakes|\d+ rules|\d+ lessons|\d+ secrets)\b", lower_text):
            hook_type = "LIST"
        elif re.search(r"\b(i (spent|tested|tried|built|lost|made|quit)|after \d+ years|my experience|what i learned|my journey|how i grew)\b", lower_text):
            hook_type = "PERSONAL_EXPERIENCE"
        elif any(phrase in lower_text for phrase in [
            "the day i", "from 0 to", "when i started", "my story", "storytime",
        ]):
            hook_type = "STORY"
        elif any(phrase in lower_text for phrase in [
            "the problem with", "struggling to", "why your", "never make this", "biggest mistake",
        ]):
            hook_type = "PROBLEM"
        elif any(phrase in lower_text for phrase in [
            "in 30 days", "double your", "scale to", "get your first", "guaranteed to", "will change your",
        ]):
            hook_type = "PROMISE"
        elif re.search(r"\b(\d+[\%kmb]?|\$\d+)\b", lower_text):
            hook_type = "STATISTIC"

        norm_ctype = (content_type or "video").lower()
        if norm_ctype == "reel":
            format_type = "Reel"
        elif norm_ctype in ("carousel", "carousel_album"):
            format_type = "Carousel"
        elif norm_ctype in ("image", "photo"):
            format_type = "Image"
        elif norm_ctype in ("story",):
            format_type = "Story"
        elif duration_seconds is not None:
            format_type = "short-form" if duration_seconds <= 90 else "long-form"
        elif norm_ctype == "video":
            format_type = "short-form"
        else:
            format_type = "Post"

        # 3. Duration bucket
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
        elif format_type == "Reel":
            duration_bucket = "30-45s"  # Default estimated Reel bucket

        # 4. CTA Extraction
        cta_type = "NONE"
        if any(w in lower_text for w in ["comment", "drop a comment", "comment below", "type '", "reply with"]):
            cta_type = "COMMENT"
        elif any(w in lower_text for w in ["save this", "save for later", "bookmark this", "hit save"]):
            cta_type = "SAVE"
        elif any(w in lower_text for w in ["share this", "send this", "tag a friend", "forward to"]):
            cta_type = "SHARE"
        elif any(w in lower_text for w in ["follow for", "follow @", "follow me", "hit follow"]):
            cta_type = "FOLLOW"
        elif any(w in lower_text for w in ["link in bio", "check my bio", "link in profile"]):
            cta_type = "LINK_IN_BIO"

        # 5. Topic extraction (Hashtags prioritized, then keywords)
        raw_hashtags = meta.get("hashtags") or re.findall(r"#([\w]+)", text)
        hashtags = [h for h in raw_hashtags if not h.isdigit()]
        if hashtags:
            # Pick first non-generic hashtag
            generic_tags = {"viral", "fyp", "explore", "trending", "reels", "instagood", "instagram", "video"}
            meaningful = [h.lower().replace("_", " ") for h in hashtags if h.lower() not in generic_tags]
            primary_topic = meaningful[0] if meaningful else hashtags[0].lower()
        else:
            words = re.findall(r"[a-z]{4,}", lower_text)
            stopwords = {
                "this", "that", "with", "from", "your", "what", "when", "make", "just",
                "have", "more", "like", "will", "some", "about", "into", "over", "after",
                "then", "them", "these", "video", "shorts", "reels", "youtube", "tiktok",
                "most", "their", "there", "were", "been", "doing", "fail", "year", "first",
                "here", "part", "stop", "never", "always", "every", "going", "could", "should",
                "today", "watch", "check", "click", "post", "share", "follow", "comment"
            }
            candidates = [w for w in words if w not in stopwords]
            primary_topic = candidates[0] if candidates else "general"

        return {
            "hook_type": hook_type,
            "format": format_type,
            "duration_bucket": duration_bucket,
            "cta_type": cta_type,
            "topic": primary_topic,
            "hashtags": hashtags[:5] if hashtags else [],
        }

    async def compute_baselines(self, user_id: UUID, platform: str | None = None) -> dict[str, Any]:
        """Calculate creator baselines using robust medians."""
        return await self.performance_repo.get_creator_baseline(user_id, platform=platform)

    def evaluate_snapshot(
        self,
        snapshot: dict[str, Any],
        baseline: dict[str, Any],
        content: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Compare an Instagram/social snapshot against the creator baseline and produce evidence records."""
        evidence_items: list[dict[str, Any]] = []
        user_id = snapshot.get("user_id") or content.get("user_id")
        content_id = str(content.get("id") or snapshot.get("social_content_id"))
        platform = snapshot.get("platform") or content.get("platform", "all")

        features = self.extract_features(
            title=content.get("title") or "",
            caption=content.get("caption") or "",
            duration_seconds=content.get("duration_seconds"),
            content_type=content.get("content_type") or "video",
            metadata=content.get("metadata_json"),
        )

        title_preview = content.get("title") or (content.get("caption") or "")[:60]

        # 1. Reach comparison (Primary metric for Instagram)
        reach = snapshot.get("reach")
        baseline_reach = baseline.get("median_reach", 0.0)
        if reach is not None and baseline_reach > 0:
            rel_delta = (reach - baseline_reach) / baseline_reach
            ratio = round(float(reach / baseline_reach), 2)
            evidence_items.append({
                "user_id": user_id,
                "source_type": "CONTENT",
                "source_id": content_id,
                "metric": "reach",
                "metric_value": float(reach),
                "baseline_value": float(baseline_reach),
                "comparison_value": ratio,
                "relative_delta": round(float(rel_delta), 4),
                "observation_count": 1,
                "platform": platform,
                "metadata": {
                    "features": features,
                    "title": title_preview,
                    "ratio": ratio,
                    "metric_label": f"{ratio}× baseline reach",
                },
            })

        # 2. Views / Plays comparison (for Reels and Videos)
        views = snapshot.get("views")
        baseline_views = baseline.get("median_views", 0.0)
        if views is not None and baseline_views > 0:
            rel_delta = (views - baseline_views) / baseline_views
            ratio = round(float(views / baseline_views), 2)
            evidence_items.append({
                "user_id": user_id,
                "source_type": "CONTENT",
                "source_id": content_id,
                "metric": "views",
                "metric_value": float(views),
                "baseline_value": float(baseline_views),
                "comparison_value": ratio,
                "relative_delta": round(float(rel_delta), 4),
                "observation_count": 1,
                "platform": platform,
                "metadata": {
                    "features": features,
                    "title": title_preview,
                    "ratio": ratio,
                },
            })

        # 3. Saves comparison (High intent signal for Instagram carousels and reels)
        saves = snapshot.get("saves")
        baseline_saves = baseline.get("median_saves", 0.0)
        if saves is not None and baseline_saves > 0:
            rel_delta = (saves - baseline_saves) / baseline_saves
            ratio = round(float(saves / baseline_saves), 2)
            evidence_items.append({
                "user_id": user_id,
                "source_type": "CONTENT",
                "source_id": content_id,
                "metric": "saves",
                "metric_value": float(saves),
                "baseline_value": float(baseline_saves),
                "comparison_value": ratio,
                "relative_delta": round(float(rel_delta), 4),
                "observation_count": 1,
                "platform": platform,
                "metadata": {
                    "features": features,
                    "title": title_preview,
                    "ratio": ratio,
                },
            })

        # 4. Shares comparison
        shares = snapshot.get("shares")
        baseline_shares = baseline.get("median_shares", 0.0)
        if shares is not None and baseline_shares > 0:
            rel_delta = (shares - baseline_shares) / baseline_shares
            ratio = round(float(shares / baseline_shares), 2)
            evidence_items.append({
                "user_id": user_id,
                "source_type": "CONTENT",
                "source_id": content_id,
                "metric": "shares",
                "metric_value": float(shares),
                "baseline_value": float(baseline_shares),
                "comparison_value": ratio,
                "relative_delta": round(float(rel_delta), 4),
                "observation_count": 1,
                "platform": platform,
                "metadata": {
                    "features": features,
                    "title": title_preview,
                    "ratio": ratio,
                },
            })

        # 5. Engagement rate comparison
        engagement = snapshot.get("engagement_rate")
        baseline_eng = baseline.get("median_engagement_rate", 0.0)
        if engagement is not None and baseline_eng > 0:
            rel_delta = (engagement - baseline_eng) / baseline_eng
            ratio = round(float(engagement / baseline_eng), 2)
            evidence_items.append({
                "user_id": user_id,
                "source_type": "CONTENT",
                "source_id": content_id,
                "metric": "engagement",
                "metric_value": float(engagement),
                "baseline_value": float(baseline_eng),
                "comparison_value": ratio,
                "relative_delta": round(float(rel_delta), 4),
                "observation_count": 1,
                "platform": platform,
                "metadata": {
                    "features": features,
                    "title": title_preview,
                },
            })

        # 6. Retention comparison (avg_view_percentage if available)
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
                "comparison_value": round(float(retention - baseline_retention), 2),
                "relative_delta": round(float(rel_delta), 4),
                "observation_count": 1,
                "platform": platform,
                "metadata": {
                    "features": features,
                    "title": title_preview,
                    "point_difference": round(float(retention - baseline_retention), 1),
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

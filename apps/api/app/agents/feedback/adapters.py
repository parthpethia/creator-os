"""Platform-specific metric adapters → normalized schema."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.agents.feedback.schemas import IngestPayload, NormalizedMetrics, Platform


class PlatformAdapter:
    platform: Platform

    def normalize(self, payload: IngestPayload) -> NormalizedMetrics:
        raise NotImplementedError


class TikTokAdapter(PlatformAdapter):
    platform = Platform.TIKTOK

    def normalize(self, payload: IngestPayload) -> NormalizedMetrics:
        m = payload.metrics
        views = int(m.get("video_views") or m.get("views") or 0)
        impressions = int(m.get("impressions") or views)
        return NormalizedMetrics(
            platform=self.platform,
            source=payload.source,
            workflow_run_id=payload.workflow_run_id,
            content_outcome_id=payload.content_outcome_id,
            creator_id=payload.creator_id,
            impressions=impressions,
            views=views,
            watch_duration_ms=int(m.get("total_play_time_ms") or m.get("watch_duration_ms") or 0),
            avg_watch_pct=_f(m.get("average_watch_time_pct") or m.get("avg_watch_pct")),
            ctr=_f(m.get("ctr") or m.get("click_through_rate")),
            shares=int(m.get("shares") or 0),
            saves=int(m.get("favorites") or m.get("saves") or 0),
            comments=int(m.get("comments") or 0),
            conversions=float(m.get("conversions") or 0),
            creator_edits=int(m.get("creator_edits") or 0),
            retention_curve=list(payload.retention_curve or m.get("retention_curve") or []),
            snapshot_at=payload.snapshot_at or datetime.now(timezone.utc),
            raw=dict(m),
            lineage={"adapter": "tiktok"},
        )


class YouTubeShortsAdapter(PlatformAdapter):
    platform = Platform.YOUTUBE_SHORTS

    def normalize(self, payload: IngestPayload) -> NormalizedMetrics:
        m = payload.metrics
        views = int(m.get("views") or 0)
        impressions = int(m.get("impressions") or views)
        watch_ms = int(m.get("estimated_minutes_watched", 0) * 60_000) if m.get("estimated_minutes_watched") else int(
            m.get("watch_duration_ms") or 0
        )
        return NormalizedMetrics(
            platform=self.platform,
            source=payload.source,
            workflow_run_id=payload.workflow_run_id,
            content_outcome_id=payload.content_outcome_id,
            creator_id=payload.creator_id,
            impressions=impressions,
            views=views,
            watch_duration_ms=watch_ms,
            avg_watch_pct=_f(m.get("average_view_duration_pct") or m.get("avg_watch_pct")),
            ctr=_f(m.get("ctr") or m.get("card_click_rate")),
            shares=int(m.get("shares") or 0),
            saves=int(m.get("saves") or m.get("playlist_adds") or 0),
            comments=int(m.get("comments") or 0),
            conversions=float(m.get("conversions") or m.get("subscribers_gained") or 0) / max(views, 1),
            creator_edits=int(m.get("creator_edits") or 0),
            retention_curve=list(payload.retention_curve or m.get("audience_retention") or []),
            raw=dict(m),
            lineage={"adapter": "youtube_shorts"},
        )


class InstagramReelsAdapter(PlatformAdapter):
    platform = Platform.INSTAGRAM_REELS

    def normalize(self, payload: IngestPayload) -> NormalizedMetrics:
        m = payload.metrics
        views = int(m.get("plays") or m.get("views") or 0)
        impressions = int(m.get("impressions") or m.get("reach") or views)
        return NormalizedMetrics(
            platform=self.platform,
            source=payload.source,
            workflow_run_id=payload.workflow_run_id,
            content_outcome_id=payload.content_outcome_id,
            creator_id=payload.creator_id,
            impressions=impressions,
            views=views,
            watch_duration_ms=int(m.get("watch_duration_ms") or 0),
            avg_watch_pct=_f(m.get("avg_watch_pct")),
            ctr=_f(m.get("ctr") or m.get("profile_visits_rate")),
            shares=int(m.get("shares") or m.get("sends") or 0),
            saves=int(m.get("saves") or 0),
            comments=int(m.get("comments") or 0),
            conversions=float(m.get("conversions") or 0),
            creator_edits=int(m.get("creator_edits") or 0),
            retention_curve=list(payload.retention_curve or []),
            raw=dict(m),
            lineage={"adapter": "instagram_reels"},
        )


class ManualFeedbackAdapter(PlatformAdapter):
    platform = Platform.MANUAL

    def normalize(self, payload: IngestPayload) -> NormalizedMetrics:
        fb = payload.creator_feedback or payload.metrics
        rating = _f(fb.get("rating") or fb.get("creator_rating"))
        return NormalizedMetrics(
            platform=self.platform,
            source=payload.source,
            workflow_run_id=payload.workflow_run_id,
            content_outcome_id=payload.content_outcome_id,
            creator_id=payload.creator_id,
            creator_rating=rating,
            creator_edits=int(fb.get("edit_count") or fb.get("creator_edits") or 0),
            raw=dict(fb),
            lineage={"adapter": "manual"},
        )


class ApprovalBehaviorAdapter(PlatformAdapter):
    platform = Platform.APPROVAL

    def normalize(self, payload: IngestPayload) -> NormalizedMetrics:
        appr = payload.approval or payload.metrics
        decision = str(appr.get("decision") or appr.get("approval_decision") or "")
        revisions = int(appr.get("revision_count") or 0)
        return NormalizedMetrics(
            platform=self.platform,
            source=payload.source,
            workflow_run_id=payload.workflow_run_id,
            content_outcome_id=payload.content_outcome_id,
            creator_id=payload.creator_id,
            approval_decision=decision,
            creator_edits=revisions,
            raw=dict(appr),
            lineage={"adapter": "approval"},
        )


_ADAPTERS: dict[Platform, PlatformAdapter] = {
    Platform.TIKTOK: TikTokAdapter(),
    Platform.YOUTUBE_SHORTS: YouTubeShortsAdapter(),
    Platform.INSTAGRAM_REELS: InstagramReelsAdapter(),
    Platform.MANUAL: ManualFeedbackAdapter(),
    Platform.APPROVAL: ApprovalBehaviorAdapter(),
}


def get_adapter(platform: Platform) -> PlatformAdapter:
    adapter = _ADAPTERS.get(platform)
    if not adapter:
        return ManualFeedbackAdapter()
    return adapter


def _f(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

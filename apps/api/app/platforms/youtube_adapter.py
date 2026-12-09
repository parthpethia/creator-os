"""YouTube platform adapter — OAuth, Data API v3, and Analytics API.

Implements the SocialPlatformAdapter interface for YouTube, providing:
- OAuth 2.0 authorization and token management
- Channel profile discovery
- Video/Shorts content listing with pagination
- YouTube Analytics API for performance metrics
- Rate limiting with exponential backoff
"""

from __future__ import annotations

import logging
import secrets
import urllib.parse
from datetime import datetime, timedelta, timezone
from os import getenv
from typing import Any

import httpx

from app.platforms.base import (
    ContentMetrics,
    ContentType,
    OAuthResult,
    PlatformAPIError,
    PlatformAuthError,
    PlatformRateLimitError,
    PlatformType,
    SocialContentItem,
    SocialPlatformAdapter,
    SocialProfile,
    SyncResult,
)

logger = logging.getLogger(__name__)

# YouTube API endpoints
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
YT_DATA_API = "https://www.googleapis.com/youtube/v3"
YT_ANALYTICS_API = "https://youtubeanalytics.googleapis.com/v2"

# Scopes — minimum necessary for read-only analytics
YOUTUBE_READONLY_SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]

# Rate limiting defaults
MAX_RETRIES = 3
BASE_BACKOFF_SECONDS = 1.0
MAX_VIDEOS_PER_PAGE = 50

# Shorts classification heuristic
SHORTS_MAX_DURATION_SECONDS = 60


def _parse_duration(iso_duration: str) -> int:
    """Parse ISO 8601 duration (PT1H2M3S) to seconds."""
    if not iso_duration or not iso_duration.startswith("PT"):
        return 0
    
    duration = iso_duration[2:]  # Remove 'PT'
    hours = minutes = seconds = 0
    
    if "H" in duration:
        h_part, duration = duration.split("H")
        hours = int(h_part)
    if "M" in duration:
        m_part, duration = duration.split("M")
        minutes = int(m_part)
    if "S" in duration:
        s_part = duration.replace("S", "")
        seconds = int(s_part) if s_part else 0
    
    return hours * 3600 + minutes * 60 + seconds


class YouTubeAdapter(SocialPlatformAdapter):
    """YouTube platform adapter using Data API v3 and Analytics API."""

    def __init__(self) -> None:
        self._client_id = getenv("YOUTUBE_CLIENT_ID", "")
        self._client_secret = getenv("YOUTUBE_CLIENT_SECRET", "")

    @property
    def platform(self) -> PlatformType:
        return PlatformType.YOUTUBE

    @property
    def _is_configured(self) -> bool:
        return bool(self._client_id and self._client_secret)

    def get_authorization_url(
        self,
        redirect_uri: str,
        state: str,
        scopes: list[str] | None = None,
    ) -> str:
        """Generate Google OAuth 2.0 authorization URL for YouTube."""
        params = {
            "client_id": self._client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(scopes or YOUTUBE_READONLY_SCOPES),
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
        return f"{GOOGLE_AUTH_URL}?{urllib.parse.urlencode(params)}"

    async def handle_callback(
        self,
        code: str,
        redirect_uri: str,
        state: str,
    ) -> OAuthResult:
        """Exchange authorization code for access/refresh tokens."""
        if not self._is_configured:
            logger.warning("YouTube OAuth not configured — using mock tokens for development")
            return self._mock_callback(code)

        payload = {
            "code": code,
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }

        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(GOOGLE_TOKEN_URL, data=payload)
            
            if resp.status_code == 429:
                raise PlatformRateLimitError(
                    PlatformType.YOUTUBE,
                    retry_after=int(resp.headers.get("Retry-After", 60)),
                )
            
            if not resp.is_success:
                error_data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
                raise PlatformAuthError(
                    PlatformType.YOUTUBE,
                    f"Token exchange failed: {error_data.get('error_description', resp.status_code)}",
                )

            data = resp.json()
            expires_in = int(data.get("expires_in", 3600))
            expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

            access_token = data["access_token"]
            
            # Fetch profile immediately
            profile = await self.get_profile(access_token)

            return OAuthResult(
                access_token=access_token,
                refresh_token=data.get("refresh_token"),
                expires_at=expires_at,
                scopes=data.get("scope", "").split(),
                platform_account_id=profile.platform_account_id,
                profile=profile,
            )

    async def refresh_token(self, refresh_token: str) -> OAuthResult:
        """Refresh an expired YouTube access token."""
        if not self._is_configured:
            return self._mock_refresh(refresh_token)

        payload = {
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }

        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(GOOGLE_TOKEN_URL, data=payload)

            if resp.status_code == 400:
                error_data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
                if error_data.get("error") == "invalid_grant":
                    raise PlatformAuthError(
                        PlatformType.YOUTUBE,
                        "Refresh token revoked or expired. Reconnection required.",
                        reauth_required=True,
                    )
            
            if resp.status_code == 429:
                raise PlatformRateLimitError(PlatformType.YOUTUBE)
            
            if not resp.is_success:
                raise PlatformAuthError(
                    PlatformType.YOUTUBE,
                    f"Token refresh failed with status {resp.status_code}",
                )

            data = resp.json()
            expires_in = int(data.get("expires_in", 3600))

            return OAuthResult(
                access_token=data["access_token"],
                refresh_token=refresh_token,  # Google doesn't always return new refresh token
                expires_at=datetime.now(timezone.utc) + timedelta(seconds=expires_in),
                scopes=data.get("scope", "").split(),
            )

    async def revoke_token(self, access_token: str) -> bool:
        """Revoke YouTube/Google OAuth access."""
        if access_token.startswith("mock_"):
            return True

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    GOOGLE_REVOKE_URL,
                    params={"token": access_token},
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
                return resp.is_success
        except Exception as exc:
            logger.warning("YouTube token revocation failed (best-effort): %s", exc)
            return False

    async def get_profile(self, access_token: str) -> SocialProfile:
        """Fetch the authenticated YouTube channel profile."""
        if access_token.startswith("mock_"):
            return self._mock_profile()

        data = await self._api_get(
            access_token,
            f"{YT_DATA_API}/channels",
            params={"part": "snippet,statistics", "mine": "true"},
        )

        items = data.get("items", [])
        if not items:
            raise PlatformAPIError(PlatformType.YOUTUBE, "No channel found for this account")

        channel = items[0]
        snippet = channel.get("snippet", {})
        stats = channel.get("statistics", {})
        thumbnails = snippet.get("thumbnails", {})

        return SocialProfile(
            platform=PlatformType.YOUTUBE,
            platform_account_id=channel["id"],
            username=snippet.get("customUrl", "").lstrip("@") or snippet.get("title", ""),
            display_name=snippet.get("title", ""),
            profile_picture_url=(thumbnails.get("default") or {}).get("url"),
            subscriber_count=int(stats.get("subscriberCount", 0)) if not stats.get("hiddenSubscriberCount") else None,
            bio=snippet.get("description", ""),
            url=f"https://www.youtube.com/channel/{channel['id']}",
            raw_data={"channel_id": channel["id"]},
        )

    async def list_content(
        self,
        access_token: str,
        *,
        since: datetime | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[SocialContentItem], str | None]:
        """List YouTube videos for the authenticated channel."""
        if access_token.startswith("mock_"):
            return self._mock_content(), None

        # Step 1: Resolve the channel's uploads playlist (1 quota unit vs 100 for search)
        channel_data = await self._api_get(
            access_token,
            f"{YT_DATA_API}/channels",
            params={"part": "contentDetails", "mine": "true"},
        )
        channels = channel_data.get("items", [])
        if not channels:
            return [], None

        uploads_playlist_id = (
            channels[0]
            .get("contentDetails", {})
            .get("relatedPlaylists", {})
            .get("uploads")
        )
        if not uploads_playlist_id:
            return [], None

        playlist_params: dict[str, Any] = {
            "part": "contentDetails",
            "playlistId": uploads_playlist_id,
            "maxResults": min(limit, MAX_VIDEOS_PER_PAGE),
        }
        if cursor:
            playlist_params["pageToken"] = cursor

        playlist_data = await self._api_get(
            access_token, f"{YT_DATA_API}/playlistItems", params=playlist_params,
        )

        video_ids: list[str] = []
        reached_since_cutoff = False
        for item in playlist_data.get("items", []):
            details = item.get("contentDetails", {})
            vid_id = details.get("videoId")
            if not vid_id:
                continue
            if since:
                pub_str = details.get("videoPublishedAt", "")
                if pub_str:
                    try:
                        pub_dt = datetime.fromisoformat(pub_str.replace("Z", "+00:00"))
                        if pub_dt < since:
                            reached_since_cutoff = True
                            continue
                    except (ValueError, TypeError):
                        pass
            video_ids.append(vid_id)

        if not video_ids:
            return [], None

        # Step 2: Get full video details (snippet + statistics + contentDetails)
        video_data = await self._api_get(
            access_token,
            f"{YT_DATA_API}/videos",
            params={
                "part": "snippet,statistics,contentDetails",
                "id": ",".join(video_ids),
            },
        )

        items: list[SocialContentItem] = []
        for video in video_data.get("items", []):
            vid_id = video["id"]
            snippet = video.get("snippet", {})
            content_details = video.get("contentDetails", {})
            
            duration = _parse_duration(content_details.get("duration", ""))
            content_type = ContentType.SHORT if duration <= SHORTS_MAX_DURATION_SECONDS and duration > 0 else ContentType.VIDEO

            thumbnails = snippet.get("thumbnails", {})
            thumbnail_url = (
                (thumbnails.get("maxres") or thumbnails.get("high") or thumbnails.get("default") or {}).get("url")
            )

            published_str = snippet.get("publishedAt", "")
            published_at = None
            if published_str:
                try:
                    published_at = datetime.fromisoformat(published_str.replace("Z", "+00:00"))
                except (ValueError, TypeError):
                    pass

            items.append(SocialContentItem(
                platform=PlatformType.YOUTUBE,
                platform_content_id=vid_id,
                content_type=content_type,
                title=snippet.get("title"),
                description=snippet.get("description"),
                url=f"https://www.youtube.com/watch?v={vid_id}",
                thumbnail_url=thumbnail_url,
                published_at=published_at,
                duration_seconds=duration if duration > 0 else None,
                tags=snippet.get("tags", []),
                metadata={
                    "category_id": snippet.get("categoryId"),
                    "channel_id": snippet.get("channelId"),
                    "live_broadcast_content": snippet.get("liveBroadcastContent"),
                },
            ))

        next_cursor = None if reached_since_cutoff else playlist_data.get("nextPageToken")
        return items, next_cursor

    async def get_analytics(
        self,
        access_token: str,
        content_ids: list[str],
    ) -> list[ContentMetrics]:
        """Fetch YouTube video statistics and analytics.
        
        Uses the Data API for basic stats (views, likes, comments)
        and YouTube Analytics API for advanced metrics (watch time,
        impressions, CTR, subscriber changes).
        """
        if not content_ids:
            return []
        
        if access_token.startswith("mock_"):
            return self._mock_analytics(content_ids)

        now = datetime.now(timezone.utc)
        results: list[ContentMetrics] = []

        # Step 1: Basic statistics from Data API v3
        for i in range(0, len(content_ids), MAX_VIDEOS_PER_PAGE):
            batch = content_ids[i:i + MAX_VIDEOS_PER_PAGE]
            data = await self._api_get(
                access_token,
                f"{YT_DATA_API}/videos",
                params={
                    "part": "statistics",
                    "id": ",".join(batch),
                },
            )

            for video in data.get("items", []):
                stats = video.get("statistics", {})
                vid_id = video["id"]

                results.append(ContentMetrics(
                    platform_content_id=vid_id,
                    snapshot_at=now,
                    views=_safe_int(stats.get("viewCount")),
                    likes=_safe_int(stats.get("likeCount")),
                    comments=_safe_int(stats.get("commentCount")),
                    # favoriteCount is deprecated and not meaningful
                    raw_metrics={"source": "data_api_v3", "statistics": stats},
                ))

        # Step 2: Try YouTube Analytics API for advanced metrics
        # Analytics API works on date ranges for the entire channel
        try:
            analytics_data = await self._fetch_analytics_api(
                access_token, content_ids, now,
            )
            # Merge analytics data into results
            analytics_by_id = {row["video_id"]: row for row in analytics_data}
            for metric in results:
                extra = analytics_by_id.get(metric.platform_content_id)
                if extra:
                    metric.watch_time_seconds = extra.get("watch_time_seconds")
                    metric.avg_view_duration_seconds = extra.get("avg_view_duration_seconds")
                    metric.avg_view_percentage = extra.get("avg_view_percentage")
                    metric.impressions = extra.get("impressions")
                    metric.click_through_rate = extra.get("click_through_rate")
                    metric.followers_gained = extra.get("subscribers_gained")
                    metric.followers_lost = extra.get("subscribers_lost")
                    metric.shares = extra.get("shares")
                    metric.raw_metrics.update({"analytics_api": extra})
        except Exception as exc:
            # Analytics API may not be available for all accounts
            logger.warning("YouTube Analytics API unavailable, using basic stats only: %s", exc)

        return results

    async def _fetch_analytics_api(
        self,
        access_token: str,
        video_ids: list[str],
        now: datetime,
    ) -> list[dict[str, Any]]:
        """Fetch per-video analytics from YouTube Analytics API."""
        # YouTube Analytics API supports filtering by video
        # but queries are date-range based
        start_date = (now - timedelta(days=365)).strftime("%Y-%m-%d")
        end_date = now.strftime("%Y-%m-%d")

        core_metrics = (
            "views,estimatedMinutesWatched,averageViewDuration,"
            "averageViewPercentage,likes,comments,shares,"
            "subscribersGained,subscribersLost"
        )
        extended_metrics = f"{core_metrics},annotationImpressions,annotationClickThroughRate"

        results = []
        # Process in batches of 200 (API filter limit)
        for i in range(0, len(video_ids), 200):
            batch = video_ids[i:i + 200]
            filters = f"video=={','.join(batch)}"

            try:
                try:
                    data = await self._api_get(
                        access_token,
                        f"{YT_ANALYTICS_API}/reports",
                        params={
                            "ids": "channel==MINE",
                            "startDate": start_date,
                            "endDate": end_date,
                            "metrics": extended_metrics,
                            "dimensions": "video",
                            "filters": filters,
                            "sort": "-views",
                        },
                    )
                except PlatformAPIError as exc:
                    if exc.status_code != 400:
                        raise
                    data = await self._api_get(
                        access_token,
                        f"{YT_ANALYTICS_API}/reports",
                        params={
                            "ids": "channel==MINE",
                            "startDate": start_date,
                            "endDate": end_date,
                            "metrics": core_metrics,
                            "dimensions": "video",
                            "filters": filters,
                            "sort": "-views",
                        },
                    )

                column_headers = [h.get("name", "") for h in data.get("columnHeaders", [])]
                for row in data.get("rows", []):
                    row_dict = dict(zip(column_headers, row))
                    vid_id = row_dict.get("video", "")
                    if vid_id:
                        results.append({
                            "video_id": vid_id,
                            "watch_time_seconds": (row_dict.get("estimatedMinutesWatched") or 0) * 60,
                            "avg_view_duration_seconds": row_dict.get("averageViewDuration"),
                            "avg_view_percentage": row_dict.get("averageViewPercentage"),
                            "shares": _safe_int(row_dict.get("shares")),
                            "subscribers_gained": _safe_int(row_dict.get("subscribersGained")),
                            "subscribers_lost": _safe_int(row_dict.get("subscribersLost")),
                            "impressions": _safe_int(row_dict.get("annotationImpressions")),
                            "click_through_rate": row_dict.get("annotationClickThroughRate"),
                        })
            except PlatformRateLimitError:
                raise
            except Exception as exc:
                logger.debug("Analytics API batch query failed: %s", exc)

        return results

    # --- HTTP helper with retry/backoff ---

    async def _api_get(
        self,
        access_token: str,
        url: str,
        params: dict[str, Any] | None = None,
        retries: int = MAX_RETRIES,
    ) -> dict[str, Any]:
        """Make an authenticated GET request with retry and backoff."""
        import asyncio

        headers = {"Authorization": f"Bearer {access_token}"}
        
        for attempt in range(retries + 1):
            try:
                async with httpx.AsyncClient(timeout=20.0) as client:
                    resp = await client.get(url, headers=headers, params=params)

                if resp.status_code == 429:
                    retry_after = int(resp.headers.get("Retry-After", BASE_BACKOFF_SECONDS * (2 ** attempt)))
                    if attempt < retries:
                        logger.info("YouTube API rate limited, retrying in %ds (attempt %d/%d)", retry_after, attempt + 1, retries)
                        await asyncio.sleep(retry_after)
                        continue
                    raise PlatformRateLimitError(PlatformType.YOUTUBE, retry_after=retry_after)

                if resp.status_code == 401:
                    raise PlatformAuthError(
                        PlatformType.YOUTUBE,
                        "Access token expired or invalid",
                        reauth_required=True,
                    )

                if resp.status_code == 403:
                    error_data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
                    errors = error_data.get("error", {}).get("errors", [])
                    if any(e.get("reason") == "quotaExceeded" for e in errors):
                        raise PlatformRateLimitError(PlatformType.YOUTUBE)
                    raise PlatformAPIError(
                        PlatformType.YOUTUBE,
                        f"Forbidden: {error_data.get('error', {}).get('message', 'Unknown')}",
                        status_code=403,
                    )

                if not resp.is_success:
                    raise PlatformAPIError(
                        PlatformType.YOUTUBE,
                        f"HTTP {resp.status_code}",
                        status_code=resp.status_code,
                    )

                return resp.json()

            except (httpx.ConnectError, httpx.ReadTimeout) as exc:
                if attempt < retries:
                    backoff = BASE_BACKOFF_SECONDS * (2 ** attempt)
                    logger.warning("YouTube API connection error, retrying in %.1fs: %s", backoff, exc)
                    await asyncio.sleep(backoff)
                    continue
                raise PlatformAPIError(PlatformType.YOUTUBE, f"Connection failed after {retries} retries: {exc}")

        raise PlatformAPIError(PlatformType.YOUTUBE, "Exhausted retries")

    # --- Mock implementations for development without API keys ---

    def _mock_callback(self, code: str) -> OAuthResult:
        """Mock OAuth callback for development."""
        return OAuthResult(
            access_token=f"mock_yt_access_{code[:8]}",
            refresh_token=f"mock_yt_refresh_{code[:8]}",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            scopes=YOUTUBE_READONLY_SCOPES,
            platform_account_id="UC_mock_channel_id",
            profile=self._mock_profile(),
        )

    def _mock_refresh(self, refresh_token: str) -> OAuthResult:
        """Mock token refresh for development."""
        return OAuthResult(
            access_token=f"mock_yt_refreshed_{secrets.token_hex(4)}",
            refresh_token=refresh_token,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            scopes=YOUTUBE_READONLY_SCOPES,
        )

    def _mock_profile(self) -> SocialProfile:
        """Mock YouTube channel profile."""
        return SocialProfile(
            platform=PlatformType.YOUTUBE,
            platform_account_id="UC_mock_channel_id",
            username="MockCreator",
            display_name="Mock Creator Channel",
            profile_picture_url=None,
            subscriber_count=12420,
            bio="A mock creator channel for development",
            url="https://www.youtube.com/channel/UC_mock_channel_id",
        )

    def _mock_content(self) -> list[SocialContentItem]:
        """Mock video content for development."""
        now = datetime.now(timezone.utc)
        return [
            SocialContentItem(
                platform=PlatformType.YOUTUBE,
                platform_content_id=f"mock_vid_{i:03d}",
                content_type=ContentType.SHORT if i % 4 == 0 else ContentType.VIDEO,
                title=title,
                description=f"Description for {title}",
                url=f"https://youtube.com/watch?v=mock_vid_{i:03d}",
                thumbnail_url=None,
                published_at=now - timedelta(days=i * 3),
                duration_seconds=45 if i % 4 == 0 else 480 + i * 30,
                tags=["ai", "productivity", "creator"],
            )
            for i, title in enumerate([
                "5 Productivity Systems for Solo Creators",
                "Why Most Creator Businesses Fail in Year 1",
                "The AI Tool Stack I Actually Use Daily",
                "30 Second Hack for Better Thumbnails",
                "Building CreatorOS: Behind the Scenes",
                "How I Grew 10K Subscribers in 90 Days",
                "Stop Making This YouTube Mistake",
                "My Complete Content Workflow Breakdown",
            ])
        ]

    def _mock_analytics(self, content_ids: list[str]) -> list[ContentMetrics]:
        """Mock analytics for development."""
        import random
        now = datetime.now(timezone.utc)
        return [
            ContentMetrics(
                platform_content_id=vid_id,
                snapshot_at=now,
                views=random.randint(800, 50000),
                likes=random.randint(50, 2000),
                comments=random.randint(10, 500),
                shares=random.randint(5, 200),
                saves=None,  # YouTube doesn't have saves
                watch_time_seconds=random.randint(10000, 500000),
                avg_view_duration_seconds=random.uniform(30, 300),
                avg_view_percentage=random.uniform(25, 75),
                impressions=random.randint(2000, 100000),
                click_through_rate=random.uniform(2.0, 12.0),
                followers_gained=random.randint(0, 50),
                followers_lost=random.randint(0, 10),
            )
            for vid_id in content_ids
        ]


def _safe_int(value: Any) -> int | None:
    """Safely convert a value to int, returning None if not possible."""
    if value is None:
        return None
    try:
        return int(value)
    except (ValueError, TypeError):
        return None

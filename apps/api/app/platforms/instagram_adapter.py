"""Instagram platform adapter — Meta OAuth, Instagram Graph API.

Implements the SocialPlatformAdapter interface for Instagram Professional
accounts (Business or Creator) using the Instagram Graph API via Meta.

Requirements:
- Meta/Facebook Developer App with Instagram Graph API enabled
- Instagram Professional account (Business or Creator)
- App Review approval for instagram_manage_insights permission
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
)

logger = logging.getLogger(__name__)

# Meta/Facebook OAuth endpoints
META_AUTH_URL = "https://www.facebook.com/v19.0/dialog/oauth"
META_TOKEN_URL = "https://graph.facebook.com/v19.0/oauth/access_token"
META_GRAPH_API = "https://graph.facebook.com/v19.0"

# Instagram Graph API scopes
INSTAGRAM_SCOPES = [
    "instagram_basic",
    "instagram_manage_insights",
    "pages_show_list",
    "pages_read_engagement",
]

# Content type mapping
INSTAGRAM_MEDIA_TYPE_MAP = {
    "IMAGE": ContentType.IMAGE,
    "VIDEO": ContentType.REEL,
    "CAROUSEL_ALBUM": ContentType.CAROUSEL,
    "REEL": ContentType.REEL,
    "STORY": ContentType.STORY,
}

# Supported media insights by type
MEDIA_INSIGHTS = {
    "IMAGE": ["impressions", "reach", "engagement", "saved"],
    "VIDEO": ["impressions", "reach", "engagement", "saved", "video_views"],
    "REEL": ["impressions", "reach", "likes", "comments", "shares", "saved", "plays", "total_interactions"],
    "CAROUSEL_ALBUM": ["impressions", "reach", "engagement", "saved"],
}


class InstagramAdapter(SocialPlatformAdapter):
    """Instagram platform adapter using Meta Graph API."""

    def __init__(self) -> None:
        self._app_id = getenv("META_APP_ID", "")
        self._app_secret = getenv("META_APP_SECRET", "")

    @property
    def platform(self) -> PlatformType:
        return PlatformType.INSTAGRAM

    @property
    def _is_configured(self) -> bool:
        return bool(self._app_id and self._app_secret)

    def get_authorization_url(
        self,
        redirect_uri: str,
        state: str,
        scopes: list[str] | None = None,
    ) -> str:
        """Generate Meta OAuth authorization URL for Instagram access."""
        params = {
            "client_id": self._app_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": ",".join(scopes or INSTAGRAM_SCOPES),
            "state": state,
        }
        return f"{META_AUTH_URL}?{urllib.parse.urlencode(params)}"

    async def handle_callback(
        self,
        code: str,
        redirect_uri: str,
        state: str,
    ) -> OAuthResult:
        """Exchange authorization code for access token via Meta OAuth."""
        if not self._is_configured:
            logger.warning("Meta/Instagram OAuth not configured — using mock tokens")
            return self._mock_callback(code)

        # Step 1: Exchange code for short-lived token
        params = {
            "client_id": self._app_id,
            "client_secret": self._app_secret,
            "redirect_uri": redirect_uri,
            "code": code,
            "grant_type": "authorization_code",
        }

        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(META_TOKEN_URL, params=params)

            if not resp.is_success:
                error_data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
                raise PlatformAuthError(
                    PlatformType.INSTAGRAM,
                    f"Token exchange failed: {error_data.get('error', {}).get('message', resp.status_code)}",
                )

            data = resp.json()
            short_lived_token = data["access_token"]

            # Step 2: Exchange for long-lived token (60 days)
            long_lived_resp = await client.get(
                META_TOKEN_URL,
                params={
                    "grant_type": "fb_exchange_token",
                    "client_id": self._app_id,
                    "client_secret": self._app_secret,
                    "fb_exchange_token": short_lived_token,
                },
            )

            if long_lived_resp.is_success:
                long_data = long_lived_resp.json()
                access_token = long_data["access_token"]
                expires_in = int(long_data.get("expires_in", 5184000))  # Default 60 days
            else:
                # Fall back to short-lived token
                access_token = short_lived_token
                expires_in = int(data.get("expires_in", 3600))

            expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

            # Step 3: Discover Instagram Business Account
            profile = await self.get_profile(access_token)

            return OAuthResult(
                access_token=access_token,
                refresh_token=None,  # Meta uses long-lived tokens instead of refresh tokens
                expires_at=expires_at,
                scopes=INSTAGRAM_SCOPES,
                platform_account_id=profile.platform_account_id,
                profile=profile,
            )

    async def refresh_token(self, refresh_token: str) -> OAuthResult:
        """Refresh a Meta long-lived token.
        
        Meta doesn't use traditional refresh tokens. Instead, long-lived
        tokens can be refreshed by exchanging them before expiry.
        The 'refresh_token' parameter here is actually the long-lived access token.
        """
        if not self._is_configured or refresh_token.startswith("mock_"):
            return self._mock_refresh(refresh_token)

        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                META_TOKEN_URL,
                params={
                    "grant_type": "fb_exchange_token",
                    "client_id": self._app_id,
                    "client_secret": self._app_secret,
                    "fb_exchange_token": refresh_token,
                },
            )

            if not resp.is_success:
                raise PlatformAuthError(
                    PlatformType.INSTAGRAM,
                    "Token refresh failed. Reconnection required.",
                    reauth_required=True,
                )

            data = resp.json()
            expires_in = int(data.get("expires_in", 5184000))

            return OAuthResult(
                access_token=data["access_token"],
                expires_at=datetime.now(timezone.utc) + timedelta(seconds=expires_in),
                scopes=INSTAGRAM_SCOPES,
            )

    async def revoke_token(self, access_token: str) -> bool:
        """Revoke Meta/Instagram access (best-effort)."""
        if access_token.startswith("mock_"):
            return True

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.delete(
                    f"{META_GRAPH_API}/me/permissions",
                    params={"access_token": access_token},
                )
                return resp.is_success
        except Exception as exc:
            logger.warning("Instagram token revocation failed (best-effort): %s", exc)
            return False

    async def get_profile(self, access_token: str) -> SocialProfile:
        """Fetch Instagram Professional account profile.
        
        This requires discovering the Instagram Business Account
        through the Facebook Page associated with the user's token.
        """
        if access_token.startswith("mock_"):
            return self._mock_profile()

        # Step 1: Get user's Facebook Pages
        pages_data = await self._api_get(
            access_token,
            f"{META_GRAPH_API}/me/accounts",
            params={"fields": "id,name,instagram_business_account"},
        )

        ig_account_id = None
        for page in pages_data.get("data", []):
            ig_biz = page.get("instagram_business_account")
            if ig_biz:
                ig_account_id = ig_biz["id"]
                break

        if not ig_account_id:
            raise PlatformAPIError(
                PlatformType.INSTAGRAM,
                "No Instagram Professional account found. Please ensure your Instagram "
                "account is a Business or Creator account linked to a Facebook Page.",
            )

        # Step 2: Get Instagram account details
        ig_data = await self._api_get(
            access_token,
            f"{META_GRAPH_API}/{ig_account_id}",
            params={"fields": "id,username,name,profile_picture_url,followers_count,media_count,biography"},
        )

        return SocialProfile(
            platform=PlatformType.INSTAGRAM,
            platform_account_id=ig_account_id,
            username=ig_data.get("username", ""),
            display_name=ig_data.get("name", ig_data.get("username", "")),
            profile_picture_url=ig_data.get("profile_picture_url"),
            subscriber_count=ig_data.get("followers_count"),
            bio=ig_data.get("biography", ""),
            url=f"https://www.instagram.com/{ig_data.get('username', '')}/",
            raw_data={"ig_account_id": ig_account_id, "media_count": ig_data.get("media_count")},
        )

    async def list_content(
        self,
        access_token: str,
        *,
        since: datetime | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[SocialContentItem], str | None]:
        """List Instagram media for the connected professional account."""
        if access_token.startswith("mock_"):
            return self._mock_content(), None

        # We need the IG account ID — get it from profile
        profile = await self.get_profile(access_token)
        ig_id = profile.platform_account_id

        params: dict[str, Any] = {
            "fields": "id,caption,media_type,media_url,thumbnail_url,permalink,timestamp,like_count,comments_count",
            "limit": min(limit, 100),
        }
        if since:
            params["since"] = int(since.timestamp())
        
        url = f"{META_GRAPH_API}/{ig_id}/media"
        if cursor:
            url = cursor  # Instagram uses full URL cursors

        data = await self._api_get(access_token, url, params=params if not cursor else None)

        items: list[SocialContentItem] = []
        for media in data.get("data", []):
            media_type = media.get("media_type", "IMAGE")
            content_type = INSTAGRAM_MEDIA_TYPE_MAP.get(media_type, ContentType.POST)

            published_at = None
            timestamp_str = media.get("timestamp", "")
            if timestamp_str:
                try:
                    published_at = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
                except (ValueError, TypeError):
                    pass

            items.append(SocialContentItem(
                platform=PlatformType.INSTAGRAM,
                platform_content_id=media["id"],
                content_type=content_type,
                caption=media.get("caption"),
                url=media.get("permalink"),
                thumbnail_url=media.get("thumbnail_url") or media.get("media_url"),
                published_at=published_at,
                metadata={
                    "media_type": media_type,
                    "like_count": media.get("like_count"),
                    "comments_count": media.get("comments_count"),
                },
            ))

        # Pagination
        paging = data.get("paging", {})
        next_cursor = paging.get("next")  # Full URL for next page

        return items, next_cursor

    async def get_analytics(
        self,
        access_token: str,
        content_ids: list[str],
    ) -> list[ContentMetrics]:
        """Fetch Instagram media insights."""
        if not content_ids:
            return []
        
        if access_token.startswith("mock_"):
            return self._mock_analytics(content_ids)

        now = datetime.now(timezone.utc)
        results: list[ContentMetrics] = []

        for media_id in content_ids:
            try:
                # First get the media type to determine available insights
                media_data = await self._api_get(
                    access_token,
                    f"{META_GRAPH_API}/{media_id}",
                    params={"fields": "media_type,like_count,comments_count"},
                )
                media_type = media_data.get("media_type", "IMAGE")
                available_metrics = MEDIA_INSIGHTS.get(media_type, ["impressions", "reach"])

                # Fetch insights
                insights_data = await self._api_get(
                    access_token,
                    f"{META_GRAPH_API}/{media_id}/insights",
                    params={"metric": ",".join(available_metrics)},
                )

                metrics_dict: dict[str, Any] = {}
                for insight in insights_data.get("data", []):
                    name = insight.get("name", "")
                    values = insight.get("values", [{}])
                    metrics_dict[name] = values[0].get("value", 0) if values else 0

                results.append(ContentMetrics(
                    platform_content_id=media_id,
                    snapshot_at=now,
                    views=metrics_dict.get("video_views") or metrics_dict.get("plays"),
                    likes=media_data.get("like_count"),
                    comments=media_data.get("comments_count"),
                    shares=metrics_dict.get("shares"),
                    saves=metrics_dict.get("saved"),
                    reach=metrics_dict.get("reach"),
                    impressions=metrics_dict.get("impressions"),
                    raw_metrics={"source": "instagram_graph_api", "insights": metrics_dict},
                ))

            except PlatformRateLimitError:
                raise
            except Exception as exc:
                logger.warning("Failed to fetch insights for Instagram media %s: %s", media_id, exc)
                # Still record basic metrics without insights
                results.append(ContentMetrics(
                    platform_content_id=media_id,
                    snapshot_at=now,
                    raw_metrics={"error": str(exc)},
                ))

        return results

    # --- HTTP helper ---

    async def _api_get(
        self,
        access_token: str,
        url: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Make an authenticated GET request to Meta Graph API."""
        import asyncio

        request_params = dict(params or {})
        # Meta uses access_token as query param
        if not url.startswith("http") or "access_token" not in url:
            request_params["access_token"] = access_token

        for attempt in range(3):
            try:
                async with httpx.AsyncClient(timeout=20.0) as client:
                    resp = await client.get(url, params=request_params)

                if resp.status_code == 429:
                    retry_after = int(resp.headers.get("Retry-After", 2 ** attempt))
                    if attempt < 2:
                        await asyncio.sleep(retry_after)
                        continue
                    raise PlatformRateLimitError(PlatformType.INSTAGRAM, retry_after=retry_after)

                if resp.status_code in (401, 190):
                    raise PlatformAuthError(
                        PlatformType.INSTAGRAM,
                        "Access token expired or invalid",
                        reauth_required=True,
                    )

                if not resp.is_success:
                    error_data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
                    raise PlatformAPIError(
                        PlatformType.INSTAGRAM,
                        f"HTTP {resp.status_code}: {error_data.get('error', {}).get('message', 'Unknown')}",
                        status_code=resp.status_code,
                    )

                return resp.json()

            except (httpx.ConnectError, httpx.ReadTimeout) as exc:
                if attempt < 2:
                    await asyncio.sleep(2 ** attempt)
                    continue
                raise PlatformAPIError(PlatformType.INSTAGRAM, f"Connection failed: {exc}")

        raise PlatformAPIError(PlatformType.INSTAGRAM, "Exhausted retries")

    # --- Mock implementations ---

    def _mock_callback(self, code: str) -> OAuthResult:
        return OAuthResult(
            access_token=f"mock_ig_access_{code[:8]}",
            expires_at=datetime.now(timezone.utc) + timedelta(days=60),
            scopes=INSTAGRAM_SCOPES,
            platform_account_id="17841400000000001",
            profile=self._mock_profile(),
        )

    def _mock_refresh(self, token: str) -> OAuthResult:
        return OAuthResult(
            access_token=f"mock_ig_refreshed_{secrets.token_hex(4)}",
            expires_at=datetime.now(timezone.utc) + timedelta(days=60),
            scopes=INSTAGRAM_SCOPES,
        )

    def _mock_profile(self) -> SocialProfile:
        return SocialProfile(
            platform=PlatformType.INSTAGRAM,
            platform_account_id="17841400000000001",
            username="mock_creator",
            display_name="Mock Creator",
            subscriber_count=8500,
            bio="Content creator | Tech & Productivity",
            url="https://www.instagram.com/mock_creator/",
        )

    def _mock_content(self) -> list[SocialContentItem]:
        now = datetime.now(timezone.utc)
        return [
            SocialContentItem(
                platform=PlatformType.INSTAGRAM,
                platform_content_id=f"mock_ig_{i:03d}",
                content_type=ContentType.REEL if i % 3 == 0 else ContentType.CAROUSEL if i % 3 == 1 else ContentType.IMAGE,
                caption=caption,
                url=f"https://www.instagram.com/p/mock_ig_{i:03d}/",
                published_at=now - timedelta(days=i * 2),
            )
            for i, caption in enumerate([
                "The 5 apps that changed my productivity 🚀",
                "Behind the scenes of my content workflow",
                "Stop scrolling, start creating ✨",
                "My morning routine as a full-time creator",
                "3 mistakes I made as a new creator",
            ])
        ]

    def _mock_analytics(self, content_ids: list[str]) -> list[ContentMetrics]:
        import random
        now = datetime.now(timezone.utc)
        return [
            ContentMetrics(
                platform_content_id=mid,
                snapshot_at=now,
                views=random.randint(500, 30000),
                likes=random.randint(100, 5000),
                comments=random.randint(5, 200),
                shares=random.randint(10, 500),
                saves=random.randint(20, 1000),
                reach=random.randint(1000, 50000),
                impressions=random.randint(2000, 80000),
            )
            for mid in content_ids
        ]

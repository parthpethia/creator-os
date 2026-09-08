"""Instagram platform adapter — Meta OAuth, Instagram Graph API.

Implements the SocialPlatformAdapter interface for Instagram Professional
accounts (Business or Creator) using the Instagram Graph API via Meta.

Requirements:
- Meta/Facebook Developer App with Instagram Graph API enabled
- Instagram Professional account (Business or Creator) linked to a Facebook Page
- Permissions: instagram_basic, instagram_manage_insights, pages_show_list, pages_read_engagement
"""

from __future__ import annotations

import logging
import re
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

# Configurable Meta Graph API version (v19.0 default)
META_API_VERSION = getenv("META_API_VERSION", "v19.0").strip().lstrip("/")
META_AUTH_URL = f"https://www.facebook.com/{META_API_VERSION}/dialog/oauth"
META_TOKEN_URL = f"https://graph.facebook.com/{META_API_VERSION}/oauth/access_token"
META_GRAPH_API = f"https://graph.facebook.com/{META_API_VERSION}"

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

# Preferred media insights by type
MEDIA_INSIGHTS_PREFERRED = {
    "IMAGE": ["impressions", "reach", "saved"],
    "VIDEO": ["impressions", "reach", "saved", "video_views"],
    "REEL": ["reach", "plays", "total_interactions", "likes", "comments", "shares", "saved"],
    "CAROUSEL_ALBUM": ["impressions", "reach", "saved"],
}

# Safe fallback insights if extended metrics fail (e.g. on older media)
MEDIA_INSIGHTS_FALLBACK = {
    "IMAGE": ["impressions", "reach"],
    "VIDEO": ["impressions", "reach"],
    "REEL": ["reach", "plays"],
    "CAROUSEL_ALBUM": ["impressions", "reach"],
}


class InstagramAdapter(SocialPlatformAdapter):
    """Instagram platform adapter using Meta Graph API."""

    def __init__(self) -> None:
        self._app_id = getenv("META_APP_ID", "").strip()
        self._app_secret = getenv("META_APP_SECRET", "").strip()

    @property
    def platform(self) -> PlatformType:
        return PlatformType.INSTAGRAM

    @property
    def is_configured(self) -> bool:
        """Check if Meta Developer App credentials are configured."""
        return bool(self._app_id and self._app_secret)

    @property
    def _is_configured(self) -> bool:
        return self.is_configured

    def get_authorization_url(
        self,
        redirect_uri: str,
        state: str,
        scopes: list[str] | None = None,
    ) -> str:
        """Generate Meta OAuth authorization URL for Instagram access."""
        if not self.is_configured:
            raise PlatformAuthError(
                PlatformType.INSTAGRAM,
                "Meta Developer App credentials (META_APP_ID, META_APP_SECRET) are not configured. "
                "Please configure them in your environment variables before initiating OAuth.",
                reauth_required=False,
            )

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
        if not self.is_configured:
            raise PlatformAuthError(
                PlatformType.INSTAGRAM,
                "Meta Developer App credentials (META_APP_ID, META_APP_SECRET) are not configured. "
                "OAuth authorization cannot proceed.",
                reauth_required=False,
            )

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
                err_msg = error_data.get("error", {}).get("message", f"HTTP {resp.status_code}")
                raise PlatformAuthError(
                    PlatformType.INSTAGRAM,
                    f"Meta authorization code exchange failed: {err_msg}",
                )

            data = resp.json()
            short_lived_token = data.get("access_token")
            if not short_lived_token:
                raise PlatformAuthError(
                    PlatformType.INSTAGRAM,
                    "No access token returned from Meta authorization code exchange.",
                )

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
                access_token = long_data.get("access_token", short_lived_token)
                expires_in = int(long_data.get("expires_in", 5184000))  # Default 60 days
            else:
                access_token = short_lived_token
                expires_in = int(data.get("expires_in", 3600))

            expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

            # Step 3: Discover and validate connected Instagram Professional Account
            profile = await self.get_profile(access_token)

            return OAuthResult(
                access_token=access_token,
                refresh_token=None,  # Meta uses long-lived tokens refreshed via fb_exchange_token
                expires_at=expires_at,
                scopes=INSTAGRAM_SCOPES,
                platform_account_id=profile.platform_account_id,
                profile=profile,
            )

    async def refresh_token(self, refresh_token: str) -> OAuthResult:
        """Refresh a Meta long-lived token.

        Meta uses long-lived tokens exchanged before expiry using fb_exchange_token.
        The 'refresh_token' parameter is the existing long-lived token.
        """
        if not self.is_configured:
            raise PlatformAuthError(
                PlatformType.INSTAGRAM,
                "Meta credentials not configured. Cannot refresh token.",
                reauth_required=True,
            )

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
                    "Instagram token refresh failed. Reconnection required.",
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
        """Revoke Meta/Instagram access permissions (best-effort)."""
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

        Discovers the linked Instagram Business/Creator account via Facebook Pages.
        """
        # Step 1: Discover linked Facebook Pages and their connected Instagram accounts
        pages_data = await self._api_get(
            access_token,
            f"{META_GRAPH_API}/me/accounts",
            params={"fields": "id,name,instagram_business_account{id,username,name,profile_picture_url,followers_count,media_count,biography}"},
        )

        ig_account_id = None
        ig_data: dict[str, Any] = {}

        for page in pages_data.get("data", []):
            ig_biz = page.get("instagram_business_account")
            if ig_biz and ig_biz.get("id"):
                ig_account_id = ig_biz["id"]
                ig_data = ig_biz
                break

        # Step 2: Fallback for direct Instagram Business tokens
        if not ig_account_id:
            try:
                me_data = await self._api_get(
                    access_token,
                    f"{META_GRAPH_API}/me",
                    params={"fields": "id,username,name,account_type"},
                )
                if me_data.get("id"):
                    ig_account_id = me_data["id"]
                    ig_data = me_data
            except Exception:
                pass

        if not ig_account_id:
            raise PlatformAPIError(
                PlatformType.INSTAGRAM,
                "No Instagram Professional account found. Please ensure your Instagram "
                "account is a Creator or Business account linked to a Facebook Page.",
            )

        # If full fields weren't populated in the page query, fetch them directly
        if not ig_data.get("followers_count") and not ig_data.get("media_count"):
            try:
                direct_data = await self._api_get(
                    access_token,
                    f"{META_GRAPH_API}/{ig_account_id}",
                    params={"fields": "id,username,name,profile_picture_url,followers_count,media_count,biography"},
                )
                ig_data.update(direct_data)
            except Exception as exc:
                logger.warning("Failed to fetch detailed profile for %s: %s", ig_account_id, exc)

        username = ig_data.get("username", "")
        display_name = ig_data.get("name") or username

        return SocialProfile(
            platform=PlatformType.INSTAGRAM,
            platform_account_id=str(ig_account_id),
            username=username,
            display_name=display_name,
            profile_picture_url=ig_data.get("profile_picture_url"),
            subscriber_count=ig_data.get("followers_count"),
            bio=ig_data.get("biography", ""),
            url=f"https://www.instagram.com/{username}/" if username else None,
            raw_data={
                "ig_account_id": ig_account_id,
                "media_count": ig_data.get("media_count"),
                "account_type": ig_data.get("account_type", "PROFESSIONAL"),
            },
        )

    async def list_content(
        self,
        access_token: str,
        *,
        since: datetime | None = None,
        cursor: str | None = None,
        limit: int = 50,
        platform_account_id: str | None = None,
    ) -> tuple[list[SocialContentItem], str | None]:
        """List Instagram media for the connected professional account with pagination and deduplication."""
        # Resolve the IG professional account ID
        if platform_account_id:
            ig_id = platform_account_id
        else:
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
            url = cursor  # Meta Graph API provides full URL next page cursors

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

            caption = media.get("caption") or ""
            hashtags = re.findall(r"#([\w]+)", caption)

            # Derive clean title / hook candidate: first sentence or first 80 chars
            clean_first_line = caption.strip().split("\n")[0] if caption else ""
            title = clean_first_line[:90].strip() if clean_first_line else None

            items.append(SocialContentItem(
                platform=PlatformType.INSTAGRAM,
                platform_content_id=str(media["id"]),
                content_type=content_type,
                title=title,
                caption=caption if caption else None,
                url=media.get("permalink"),
                thumbnail_url=media.get("thumbnail_url") or media.get("media_url"),
                published_at=published_at,
                tags=hashtags,
                metadata={
                    "media_type": media_type,
                    "like_count": media.get("like_count"),
                    "comments_count": media.get("comments_count"),
                    "hashtags": hashtags,
                    "media_url": media.get("media_url"),
                },
            ))

        # Pagination
        paging = data.get("paging", {})
        next_cursor = paging.get("next")

        return items, next_cursor

    async def get_analytics(
        self,
        access_token: str,
        content_ids: list[str],
    ) -> list[ContentMetrics]:
        """Fetch Instagram media insights with resilient error recovery for each media type."""
        if not content_ids:
            return []

        now = datetime.now(timezone.utc)
        results: list[ContentMetrics] = []

        for media_id in content_ids:
            try:
                # 1. Query media object to determine exact media_type and core counters
                media_data = await self._api_get(
                    access_token,
                    f"{META_GRAPH_API}/{media_id}",
                    params={"fields": "id,media_type,like_count,comments_count"},
                )
                media_type = media_data.get("media_type", "IMAGE")
                preferred_metrics = MEDIA_INSIGHTS_PREFERRED.get(media_type, ["impressions", "reach"])

                # 2. Fetch insights with graceful fallback if Meta reports unsupported metrics
                insights_dict: dict[str, Any] = {}
                try:
                    insights_data = await self._api_get(
                        access_token,
                        f"{META_GRAPH_API}/{media_id}/insights",
                        params={"metric": ",".join(preferred_metrics)},
                    )
                    for item in insights_data.get("data", []):
                        name = item.get("name", "")
                        vals = item.get("values", [{}])
                        insights_dict[name] = vals[0].get("value", 0) if vals else 0
                except PlatformAPIError as insight_err:
                    # Fallback to standard core reach/impressions if extended metric failed
                    logger.debug("Extended insights failed for %s, falling back to core metrics: %s", media_id, insight_err)
                    fallback_metrics = MEDIA_INSIGHTS_FALLBACK.get(media_type, ["impressions", "reach"])
                    try:
                        fb_data = await self._api_get(
                            access_token,
                            f"{META_GRAPH_API}/{media_id}/insights",
                            params={"metric": ",".join(fallback_metrics)},
                        )
                        for item in fb_data.get("data", []):
                            name = item.get("name", "")
                            vals = item.get("values", [{}])
                            insights_dict[name] = vals[0].get("value", 0) if vals else 0
                    except Exception:
                        pass

                # 3. Map into platform-neutral ContentMetrics with strict NULL vs 0 semantics
                # Views/plays: applicable for video/reels, NULL for static images
                views = None
                if media_type in ("VIDEO", "REEL"):
                    views = insights_dict.get("plays") or insights_dict.get("video_views")

                results.append(ContentMetrics(
                    platform_content_id=str(media_id),
                    snapshot_at=now,
                    views=views,
                    likes=media_data.get("like_count"),
                    comments=media_data.get("comments_count"),
                    shares=insights_dict.get("shares"),
                    saves=insights_dict.get("saved"),
                    reach=insights_dict.get("reach"),
                    impressions=insights_dict.get("impressions"),
                    raw_metrics={
                        "source": "instagram_graph_api",
                        "media_type": media_type,
                        "insights": insights_dict,
                    },
                ))

            except PlatformRateLimitError:
                raise
            except Exception as exc:
                logger.warning("Failed to fetch analytics for Instagram media %s: %s", media_id, exc)
                # Fallback: record empty snapshot with error context rather than dropping
                results.append(ContentMetrics(
                    platform_content_id=str(media_id),
                    snapshot_at=now,
                    raw_metrics={"source": "instagram_graph_api", "error": str(exc)},
                ))

        return results

    # --- HTTP helper ---

    async def _api_get(
        self,
        access_token: str,
        url: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Make an authenticated GET request to Meta Graph API with automatic retries and rate limit handling."""
        import asyncio

        request_params = dict(params or {})
        # Meta accepts access_token as query param
        if "access_token" not in request_params and ("access_token" not in url):
            request_params["access_token"] = access_token

        for attempt in range(3):
            try:
                async with httpx.AsyncClient(timeout=20.0) as client:
                    resp = await client.get(url, params=request_params)

                if resp.status_code == 429:
                    retry_after = int(resp.headers.get("Retry-After", 2 ** (attempt + 1)))
                    if attempt < 2:
                        await asyncio.sleep(retry_after)
                        continue
                    raise PlatformRateLimitError(PlatformType.INSTAGRAM, retry_after=retry_after)

                if resp.status_code in (401, 190):
                    raise PlatformAuthError(
                        PlatformType.INSTAGRAM,
                        "Instagram/Meta access token expired or invalid. Re-authorization required.",
                        reauth_required=True,
                    )

                if not resp.is_success:
                    error_data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
                    err_info = error_data.get("error", {})
                    err_code = err_info.get("code")
                    err_msg = err_info.get("message", f"HTTP {resp.status_code}")

                    # Check for rate limit error codes from Meta (code 4, 17, 32, 613)
                    if err_code in (4, 17, 32, 613):
                        raise PlatformRateLimitError(PlatformType.INSTAGRAM, retry_after=60)

                    # Check for expired/invalid token codes from Meta (code 190)
                    if err_code == 190:
                        raise PlatformAuthError(
                            PlatformType.INSTAGRAM,
                            f"Instagram session expired ({err_msg}). Please reconnect your account.",
                            reauth_required=True,
                        )

                    raise PlatformAPIError(
                        PlatformType.INSTAGRAM,
                        f"Meta Graph API error ({err_code or resp.status_code}): {err_msg}",
                        status_code=resp.status_code,
                    )

                return resp.json()

            except (httpx.ConnectError, httpx.ReadTimeout) as exc:
                if attempt < 2:
                    await asyncio.sleep(2 ** attempt)
                    continue
                raise PlatformAPIError(PlatformType.INSTAGRAM, f"Connection to Meta Graph API failed: {exc}")

        raise PlatformAPIError(PlatformType.INSTAGRAM, "Exhausted retries calling Meta Graph API")

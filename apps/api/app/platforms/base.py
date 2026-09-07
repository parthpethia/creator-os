"""Social platform adapter abstraction layer.

Provides a uniform interface for integrating social media platforms
(YouTube, Instagram, TikTok, etc.) into CreatorOS without hardcoding
platform-specific logic throughout the codebase.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID


class PlatformType(str, Enum):
    """Supported social platform identifiers."""
    YOUTUBE = "youtube"
    INSTAGRAM = "instagram"
    TIKTOK = "tiktok"
    X = "x"
    LINKEDIN = "linkedin"
    FACEBOOK = "facebook"


class ConnectionStatus(str, Enum):
    """Status of a platform connection."""
    ACTIVE = "active"
    EXPIRED = "expired"
    REAUTH_REQUIRED = "reauth_required"
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"


class ContentType(str, Enum):
    """Normalized content type across platforms."""
    VIDEO = "video"
    SHORT = "short"
    REEL = "reel"
    STORY = "story"
    CAROUSEL = "carousel"
    POST = "post"
    IMAGE = "image"
    LIVE = "live"


@dataclass
class SocialProfile:
    """Platform-neutral social account profile."""
    platform: PlatformType
    platform_account_id: str
    username: str
    display_name: str
    profile_picture_url: str | None = None
    subscriber_count: int | None = None
    bio: str | None = None
    url: str | None = None
    raw_data: dict[str, Any] = field(default_factory=dict)


@dataclass
class SocialContentItem:
    """Platform-neutral content item."""
    platform: PlatformType
    platform_content_id: str
    content_type: ContentType
    title: str | None = None
    caption: str | None = None
    description: str | None = None
    url: str | None = None
    thumbnail_url: str | None = None
    published_at: datetime | None = None
    duration_seconds: int | None = None
    tags: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ContentMetrics:
    """Platform-neutral performance metrics for a content item.
    
    Uses None to distinguish 'not available' from 0.
    A metric of None means the platform does not provide it or
    it is not available for this content type/account.
    """
    platform_content_id: str
    snapshot_at: datetime
    
    # Core engagement
    views: int | None = None
    likes: int | None = None
    comments: int | None = None
    shares: int | None = None
    saves: int | None = None
    
    # Watch metrics (video-centric)
    watch_time_seconds: float | None = None
    avg_view_duration_seconds: float | None = None
    avg_view_percentage: float | None = None
    
    # Discovery metrics
    reach: int | None = None
    impressions: int | None = None
    click_through_rate: float | None = None
    
    # Follower impact
    followers_gained: int | None = None
    followers_lost: int | None = None
    
    # Raw platform response (stripped of tokens/PII)
    raw_metrics: dict[str, Any] = field(default_factory=dict)


@dataclass
class OAuthResult:
    """Result of an OAuth token exchange or refresh."""
    access_token: str
    refresh_token: str | None = None
    expires_at: datetime | None = None
    scopes: list[str] = field(default_factory=list)
    platform_account_id: str | None = None
    profile: SocialProfile | None = None


@dataclass
class SyncResult:
    """Result of a content/metrics sync operation."""
    content_synced: int = 0
    metrics_synced: int = 0
    errors: list[str] = field(default_factory=list)
    new_cursor: str | None = None
    is_complete: bool = True


class SocialPlatformAdapter(ABC):
    """Abstract base class for social platform integrations.
    
    Each platform (YouTube, Instagram, TikTok, etc.) implements this
    interface to provide a uniform API for CreatorOS.
    """

    @property
    @abstractmethod
    def platform(self) -> PlatformType:
        """The platform this adapter handles."""
        ...

    @abstractmethod
    def get_authorization_url(
        self,
        redirect_uri: str,
        state: str,
        scopes: list[str] | None = None,
    ) -> str:
        """Generate the OAuth authorization URL for this platform.
        
        Args:
            redirect_uri: The callback URL after authorization.
            state: CSRF state token for validation.
            scopes: Optional scope override; uses default scopes if None.
            
        Returns:
            The full authorization URL to redirect the user to.
        """
        ...

    @abstractmethod
    async def handle_callback(
        self,
        code: str,
        redirect_uri: str,
        state: str,
    ) -> OAuthResult:
        """Exchange an authorization code for tokens.
        
        Args:
            code: The authorization code from the OAuth callback.
            redirect_uri: Must match the redirect_uri used in authorization.
            state: The state parameter for CSRF validation.
            
        Returns:
            OAuthResult with tokens and optionally the user profile.
        """
        ...

    @abstractmethod
    async def refresh_token(self, refresh_token: str) -> OAuthResult:
        """Refresh an expired access token.
        
        Args:
            refresh_token: The stored refresh token.
            
        Returns:
            OAuthResult with the new access token.
            
        Raises:
            PlatformAuthError: If refresh fails (token revoked, etc.)
        """
        ...

    @abstractmethod
    async def revoke_token(self, access_token: str) -> bool:
        """Revoke platform access (best-effort).
        
        Args:
            access_token: The token to revoke.
            
        Returns:
            True if revocation succeeded or was acknowledged.
        """
        ...

    @abstractmethod
    async def get_profile(self, access_token: str) -> SocialProfile:
        """Fetch the authenticated user's profile.
        
        Args:
            access_token: Valid access token.
            
        Returns:
            Normalized SocialProfile for this platform.
        """
        ...

    @abstractmethod
    async def list_content(
        self,
        access_token: str,
        *,
        since: datetime | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[list[SocialContentItem], str | None]:
        """List the creator's content from this platform.
        
        Args:
            access_token: Valid access token.
            since: Only fetch content published after this timestamp.
            cursor: Pagination cursor from a previous call.
            limit: Maximum items per page.
            
        Returns:
            Tuple of (content_items, next_cursor). next_cursor is None
            when there are no more pages.
        """
        ...

    @abstractmethod
    async def get_analytics(
        self,
        access_token: str,
        content_ids: list[str],
    ) -> list[ContentMetrics]:
        """Fetch performance metrics for specific content items.
        
        Args:
            access_token: Valid access token.
            content_ids: Platform-native content IDs to fetch metrics for.
            
        Returns:
            List of ContentMetrics, one per content item.
            Metrics that are unavailable are set to None (not 0).
        """
        ...

    async def sync(
        self,
        access_token: str,
        *,
        since: datetime | None = None,
        cursor: str | None = None,
    ) -> SyncResult:
        """Full sync: list content + fetch analytics.
        
        Default implementation calls list_content() then get_analytics().
        Subclasses can override for platform-specific optimizations.
        
        Args:
            access_token: Valid access token.
            since: Only sync content published after this timestamp.
            cursor: Resume from this pagination cursor.
            
        Returns:
            SyncResult with counts and optional next cursor.
        """
        result = SyncResult()
        all_content: list[SocialContentItem] = []
        
        next_cursor = cursor
        while True:
            items, next_cursor = await self.list_content(
                access_token, since=since, cursor=next_cursor, limit=50,
            )
            all_content.extend(items)
            result.content_synced += len(items)
            
            if not next_cursor:
                break
        
        if all_content:
            content_ids = [c.platform_content_id for c in all_content]
            # Batch in groups of 50 (common API limit)
            for i in range(0, len(content_ids), 50):
                batch = content_ids[i:i + 50]
                try:
                    metrics = await self.get_analytics(access_token, batch)
                    result.metrics_synced += len(metrics)
                except Exception as exc:
                    result.errors.append(f"Analytics batch {i//50}: {exc}")
        
        result.new_cursor = next_cursor
        result.is_complete = next_cursor is None
        return result


class PlatformAuthError(Exception):
    """Raised when platform authentication fails."""
    
    def __init__(self, platform: PlatformType, message: str, reauth_required: bool = False):
        self.platform = platform
        self.reauth_required = reauth_required
        super().__init__(f"[{platform.value}] {message}")


class PlatformRateLimitError(Exception):
    """Raised when a platform rate limit is hit."""
    
    def __init__(self, platform: PlatformType, retry_after: int | None = None):
        self.platform = platform
        self.retry_after = retry_after
        super().__init__(
            f"[{platform.value}] Rate limited"
            + (f", retry after {retry_after}s" if retry_after else "")
        )


class PlatformAPIError(Exception):
    """Raised for general platform API errors."""
    
    def __init__(self, platform: PlatformType, message: str, status_code: int | None = None):
        self.platform = platform
        self.status_code = status_code
        super().__init__(f"[{platform.value}] API error: {message}")

"""Social platform adapter registry and factory.

Provides a central registry for platform adapters so the rest of the
codebase can work with any platform through a uniform interface.
"""

from __future__ import annotations

from app.platforms.base import PlatformType, SocialPlatformAdapter

# Registry of platform adapters (populated by imports below)
_adapters: dict[PlatformType, SocialPlatformAdapter] = {}


def register_adapter(adapter: SocialPlatformAdapter) -> None:
    """Register a platform adapter in the global registry."""
    _adapters[adapter.platform] = adapter


def get_adapter(platform: PlatformType | str) -> SocialPlatformAdapter:
    """Get the adapter for a given platform.
    
    Args:
        platform: Platform enum value or string identifier.
        
    Returns:
        The registered SocialPlatformAdapter.
        
    Raises:
        ValueError: If no adapter is registered for this platform.
    """
    if isinstance(platform, str):
        platform = PlatformType(platform.lower())
    
    adapter = _adapters.get(platform)
    if adapter is None:
        raise ValueError(
            f"No adapter registered for platform '{platform.value}'. "
            f"Available: {[p.value for p in _adapters]}"
        )
    return adapter


def list_available_platforms() -> list[PlatformType]:
    """List all platforms with registered adapters."""
    return list(_adapters.keys())


def is_platform_available(platform: PlatformType | str) -> bool:
    """Check if a platform adapter is registered."""
    if isinstance(platform, str):
        try:
            platform = PlatformType(platform.lower())
        except ValueError:
            return False
    return platform in _adapters


# --- Import adapters to trigger registration ---
# Each adapter module calls register_adapter() at import time.
try:
    from app.platforms.youtube_adapter import YouTubeAdapter  # noqa: F401
    register_adapter(YouTubeAdapter())
except ImportError:
    pass

try:
    from app.platforms.instagram_adapter import InstagramAdapter  # noqa: F401
    register_adapter(InstagramAdapter())
except ImportError:
    pass

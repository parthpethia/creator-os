"""Redis connection client and health provider.

Provides a unified Redis client (using settings.redis_url) with fallback and connection checks.
"""
from __future__ import annotations

import logging
from typing import Any

import redis
from redis.asyncio import Redis as AsyncRedis

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_sync_redis_client: redis.Redis | None = None
_async_redis_client: AsyncRedis | None = None


def get_redis_client() -> redis.Redis | None:
    """Return a synchronous Redis client instance."""
    global _sync_redis_client
    if _sync_redis_client is None:
        settings = get_settings()
        try:
            _sync_redis_client = redis.from_url(
                settings.redis_url,
                socket_timeout=0.2,
                socket_connect_timeout=0.2,
                decode_responses=True,
            )
        except Exception as exc:
            logger.debug("Failed to initialize Redis client: %s", exc)
            return None
    return _sync_redis_client


def get_async_redis_client() -> AsyncRedis | None:
    """Return an asynchronous Redis client instance."""
    global _async_redis_client
    if _async_redis_client is None:
        settings = get_settings()
        try:
            _async_redis_client = AsyncRedis.from_url(
                settings.redis_url,
                socket_timeout=0.2,
                socket_connect_timeout=0.2,
                decode_responses=True,
            )
        except Exception as exc:
            logger.debug("Failed to initialize async Redis client: %s", exc)
            return None
    return _async_redis_client


def check_redis_health() -> bool:
    """Ping Redis server to check connectivity."""
    try:
        client = get_redis_client()
        if client and client.ping():
            return True
    except Exception as exc:
        logger.debug("Redis ping failed: %s", exc)
    return False


async def check_async_redis_health() -> bool:
    """Ping Redis server asynchronously."""
    try:
        client = get_async_redis_client()
        if client:
            res = await client.ping()
            return bool(res)
    except Exception as exc:
        logger.debug("Async Redis ping failed: %s", exc)
    return False

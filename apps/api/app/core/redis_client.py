import redis.asyncio as aioredis
import redis
from functools import lru_cache
from app.core.config import get_settings


@lru_cache
def get_redis_sync() -> redis.Redis:
    settings = get_settings()
    return redis.from_url(settings.redis_url, decode_responses=True)


@lru_cache
def get_redis_async() -> aioredis.Redis:
    settings = get_settings()
    return aioredis.from_url(settings.redis_url, decode_responses=True)


class RedisSessionStore:
    """Short-term session/workflow state stored in Redis with TTL."""

    def __init__(self, redis_client: aioredis.Redis | None = None, prefix: str = "agent:", ttl: int = 3600):
        self._redis = redis_client or get_redis_async()
        self._prefix = prefix
        self._ttl = ttl

    async def set(self, key: str, value: str, ttl: int | None = None) -> None:
        await self._redis.set(f"{self._prefix}{key}", value, ex=ttl or self._ttl)

    async def get(self, key: str) -> str | None:
        return await self._redis.get(f"{self._prefix}{key}")

    async def delete(self, key: str) -> None:
        await self._redis.delete(f"{self._prefix}{key}")

    async def exists(self, key: str) -> bool:
        return bool(await self._redis.exists(f"{self._prefix}{key}"))

    async def set_json(self, key: str, data: dict, ttl: int | None = None) -> None:
        import json
        await self.set(key, json.dumps(data, default=str), ttl)

    async def get_json(self, key: str) -> dict | None:
        import json
        raw = await self.get(key)
        if raw is None:
            return None
        return json.loads(raw)

    async def push_event(self, channel: str, event: dict) -> None:
        """Publish event for real-time subscribers."""
        import json
        await self._redis.publish(f"{self._prefix}events:{channel}", json.dumps(event, default=str))

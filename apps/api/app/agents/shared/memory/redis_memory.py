import json
import time
from uuid import UUID
from datetime import datetime
from typing import Any

from app.agents.base.memory import MemoryEntry, MemoryQuery, MemoryInterface


class RedisSessionMemory(MemoryInterface):
    """Short-term session memory using Redis with TTL-based expiry."""

    def __init__(self, redis_client=None, prefix: str = "memory:session:", ttl: int = 7200):
        self._redis = redis_client
        self._prefix = prefix
        self._ttl = ttl
        self._fallback: dict[str, dict[str, Any]] = {}

    async def _get_redis(self):
        if self._redis is None:
            try:
                from app.core.redis_client import get_redis_async
                self._redis = get_redis_async()
            except Exception:
                return None
        return self._redis

    async def store(self, entry: MemoryEntry) -> None:
        key = f"{self._prefix}{entry.agent_id}:{entry.id}"
        data = {
            "id": str(entry.id),
            "agent_id": entry.agent_id,
            "category": entry.category,
            "content": entry.content,
            "importance_score": entry.importance_score,
            "recency_score": entry.recency_score,
            "access_count": entry.access_count,
            "created_at": entry.created_at.isoformat(),
            "updated_at": entry.updated_at.isoformat(),
        }

        redis = await self._get_redis()
        if redis:
            await redis.set(key, json.dumps(data), ex=self._ttl)
            cat_key = f"{self._prefix}idx:{entry.agent_id}:{entry.category}"
            await redis.sadd(cat_key, str(entry.id))
            await redis.expire(cat_key, self._ttl)
        else:
            self._fallback[key] = {**data, "_expires": time.time() + self._ttl}

    async def retrieve(self, query: MemoryQuery) -> list[MemoryEntry]:
        redis = await self._get_redis()
        entries: list[MemoryEntry] = []

        if redis:
            pattern = f"{self._prefix}*"
            cursor = 0
            keys: list[str] = []
            while True:
                cursor, batch = await redis.scan(cursor, match=pattern, count=100)
                keys.extend(batch)
                if cursor == 0:
                    break

            for key in keys[: query.limit * 3]:
                raw = await redis.get(key)
                if raw:
                    data = json.loads(raw)
                    if query.categories and data.get("category") not in query.categories:
                        continue
                    if data.get("importance_score", 0) < query.min_importance:
                        continue
                    entries.append(self._deserialize(data))
        else:
            now = time.time()
            for key, data in list(self._fallback.items()):
                if data.get("_expires", 0) < now:
                    del self._fallback[key]
                    continue
                if query.categories and data.get("category") not in query.categories:
                    continue
                if data.get("importance_score", 0) < query.min_importance:
                    continue
                entries.append(self._deserialize(data))

        entries.sort(key=lambda e: e.importance_score * e.recency_score, reverse=True)
        return entries[: query.limit]

    async def summarize(self, entries: list[MemoryEntry]) -> str:
        if not entries:
            return "No memories available."

        categories = set(e.category for e in entries)
        parts = []
        for cat in categories:
            cat_entries = [e for e in entries if e.category == cat]
            parts.append(f"[{cat}] {cat_entries[0].content}")

        return " | ".join(parts)

    async def forget(self, entry_id: UUID) -> None:
        redis = await self._get_redis()
        if redis:
            pattern = f"{self._prefix}*:{entry_id}"
            cursor = 0
            while True:
                cursor, keys = await redis.scan(cursor, match=pattern, count=100)
                for key in keys:
                    await redis.delete(key)
                if cursor == 0:
                    break
        else:
            to_delete = [k for k in self._fallback if str(entry_id) in k]
            for k in to_delete:
                del self._fallback[k]

    @staticmethod
    def _deserialize(data: dict[str, Any]) -> MemoryEntry:
        return MemoryEntry(
            id=UUID(data["id"]),
            agent_id=data["agent_id"],
            category=data["category"],
            content=data["content"],
            importance_score=data["importance_score"],
            recency_score=data.get("recency_score", 0.5),
            access_count=data.get("access_count", 0),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
        )

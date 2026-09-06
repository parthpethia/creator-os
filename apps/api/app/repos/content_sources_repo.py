from __future__ import annotations

import logging
from uuid import UUID
from datetime import datetime, timezone

from app.repos.supabase_client import SupabaseRepoClient
from app.schemas.content_sources import ContentSourceOut

logger = logging.getLogger(__name__)


class ContentSourcesRepository:
    _in_memory_store: dict[str, list[ContentSourceOut]] = {}

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    async def get_by_hash(self, user_id: UUID, content_hash: str) -> ContentSourceOut | None:
        u_key = str(user_id)
        if u_key in self._in_memory_store:
            for s in self._in_memory_store[u_key]:
                if s.content_hash == content_hash:
                    return s

        try:
            res = (
                self.db.client.table("content_sources")
                .select("*")
                .eq("user_id", u_key)
                .eq("content_hash", content_hash)
                .execute()
            )
            rows = res.data or []
            if rows:
                return self._to_schema(rows[0])
        except Exception as exc:
            logger.debug("Database error looking up content source by hash: %s", exc)

        return None

    async def create(self, source: ContentSourceOut) -> ContentSourceOut:
        u_key = str(source.user_id)
        if u_key not in self._in_memory_store:
            self._in_memory_store[u_key] = []
        self._in_memory_store[u_key].append(source)

        try:
            self.db.ensure_user_row(user_id=source.user_id)
            payload = {
                "id": str(source.id),
                "user_id": u_key,
                "source_type": source.source_type,
                "source_url": source.source_url,
                "title": source.title,
                "raw_content": source.raw_content,
                "content_hash": source.content_hash,
                "status": source.status,
                "error": source.error,
                "processed_at": datetime.now(timezone.utc).isoformat(),
            }
            res = self.db.client.table("content_sources").insert(payload).execute()
            if res.data:
                return self._to_schema(res.data[0])
        except Exception as exc:
            logger.debug("Database error creating content source: %s", exc)

        return source

    async def list_by_user(self, user_id: UUID, limit: int = 50) -> list[ContentSourceOut]:
        u_key = str(user_id)
        if u_key in self._in_memory_store and self._in_memory_store[u_key]:
            return self._in_memory_store[u_key][:limit]

        try:
            res = (
                self.db.client.table("content_sources")
                .select("*")
                .eq("user_id", u_key)
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )
            rows = res.data or []
            return [self._to_schema(r) for r in rows]
        except Exception as exc:
            logger.debug("Database error listing content sources: %s", exc)

        return self._in_memory_store.get(u_key, [])[:limit]

    @staticmethod
    def _to_schema(row: dict) -> ContentSourceOut:
        return ContentSourceOut(
            id=UUID(row["id"]),
            user_id=UUID(row["user_id"]),
            source_type=row.get("source_type", "txt"),
            source_url=row.get("source_url"),
            title=row.get("title", "Untitled Source"),
            raw_content=row.get("raw_content", ""),
            content_hash=row.get("content_hash", ""),
            status=row.get("status", "ready"),
            error=row.get("error"),
            created_at=row.get("created_at"),
            processed_at=row.get("processed_at"),
        )

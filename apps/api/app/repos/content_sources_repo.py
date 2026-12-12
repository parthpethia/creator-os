from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.repos.supabase_client import RepositoryError, SupabaseRepoClient
from app.schemas.content_sources import ContentSourceOut

logger = logging.getLogger(__name__)


class ContentSourcesRepository:
    """Authoritative repository for ``content_sources`` (ingestion & retry registry)."""

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    async def get_by_id(self, user_id: UUID, source_id: UUID) -> ContentSourceOut | None:
        try:
            res = (
                self.db.client.table("content_sources")
                .select("*")
                .eq("user_id", str(user_id))
                .eq("id", str(source_id))
                .limit(1)
                .execute()
            )
            rows = self.db.ensure_data(res, "Failed to look up content source by ID")
            return self._to_schema(rows[0]) if rows else None
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to look up content source by ID: {exc}") from exc

    async def get_by_hash(self, user_id: UUID, content_hash: str) -> ContentSourceOut | None:
        try:
            res = (
                self.db.client.table("content_sources")
                .select("*")
                .eq("user_id", str(user_id))
                .eq("content_hash", content_hash)
                .limit(1)
                .execute()
            )
            rows = self.db.ensure_data(res, "Failed to look up content source by hash")
            return self._to_schema(rows[0]) if rows else None
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to look up content source by hash: {exc}") from exc

    async def get_by_external_id(
        self,
        user_id: UUID,
        external_source_id: str,
        source_type: str | None = None,
    ) -> ContentSourceOut | None:
        try:
            query = (
                self.db.client.table("content_sources")
                .select("*")
                .eq("user_id", str(user_id))
                .eq("external_source_id", external_source_id)
            )
            if source_type:
                query = query.eq("source_type", source_type)
            res = query.limit(1).execute()
            rows = self.db.ensure_data(res, "Failed to look up content source by external ID")
            return self._to_schema(rows[0]) if rows else None
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to look up content source by external ID: {exc}") from exc

    async def create(self, source: ContentSourceOut) -> ContentSourceOut:
        self.db.ensure_user_row(user_id=source.user_id)
        payload = {
            "id": str(source.id),
            "user_id": str(source.user_id),
            "source_type": source.source_type,
            "source_url": source.source_url,
            "original_filename": source.original_filename,
            "external_source_id": source.external_source_id,
            "canonical_url": source.canonical_url,
            "url_format": source.url_format,
            "title": source.title,
            "raw_content": source.raw_content,
            "content_hash": source.content_hash,
            "status": source.status,
            "extraction_status": source.extraction_status,
            "processing_status": source.processing_status,
            "retry_count": source.retry_count,
            "last_error": source.last_error,
            "retryable": source.retryable,
            "content_id": str(source.content_id) if source.content_id else None,
            "metadata_json": source.metadata_json or {},
            "error": source.error,
            "processed_at": (
                source.processed_at.isoformat()
                if isinstance(source.processed_at, datetime)
                else source.processed_at or datetime.now(timezone.utc).isoformat()
            ),
        }
        try:
            res = self.db.client.table("content_sources").insert(payload).execute()
            rows = self.db.ensure_data(res, "Failed to create content source")
            return self._to_schema(rows[0])
        except RepositoryError:
            raise
        except Exception as exc:
            # Handle concurrent duplicate insert gracefully by reading the winner row
            if "duplicate key" in str(exc).lower() or "23505" in str(exc):
                existing = await self.get_by_hash(user_id=source.user_id, content_hash=source.content_hash)
                if existing:
                    return existing
            raise RepositoryError(f"Failed to create content source: {exc}") from exc

    async def update_source(
        self,
        user_id: UUID,
        source_id: UUID,
        updates: dict[str, Any],
    ) -> ContentSourceOut:
        try:
            payload = dict(updates)
            if "content_id" in payload and payload["content_id"] is not None:
                payload["content_id"] = str(payload["content_id"])
            res = (
                self.db.client.table("content_sources")
                .update(payload)
                .eq("user_id", str(user_id))
                .eq("id", str(source_id))
                .execute()
            )
            rows = self.db.ensure_data(res, "Failed to update content source")
            if not rows:
                raise RepositoryError(f"Content source {source_id} not found for user {user_id}")
            return self._to_schema(rows[0])
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to update content source: {exc}") from exc

    async def list_by_user(
        self,
        user_id: UUID,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ContentSourceOut]:
        try:
            query = (
                self.db.client.table("content_sources")
                .select("*")
                .eq("user_id", str(user_id))
                .order("created_at", desc=True)
            )
            if offset > 0:
                query = query.range(offset, offset + limit - 1)
            else:
                query = query.limit(limit)
            res = query.execute()
            rows = self.db.ensure_data(res, "Failed to list content sources")
            return [self._to_schema(r) for r in rows]
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to list content sources: {exc}") from exc

    @staticmethod
    def _to_schema(row: dict[str, Any]) -> ContentSourceOut:
        meta = row.get("metadata_json") or {}
        if not isinstance(meta, dict):
            meta = {}
        content_id_raw = row.get("content_id")
        return ContentSourceOut(
            id=UUID(str(row["id"])),
            user_id=UUID(str(row["user_id"])),
            source_type=row.get("source_type", "txt"),
            source_url=row.get("source_url"),
            original_filename=row.get("original_filename"),
            external_source_id=row.get("external_source_id"),
            canonical_url=row.get("canonical_url"),
            url_format=row.get("url_format"),
            title=row.get("title", "Untitled Source"),
            raw_content=row.get("raw_content") or "",
            content_hash=row.get("content_hash", ""),
            status=row.get("status", "ready"),
            extraction_status=row.get("extraction_status", "completed"),
            processing_status=row.get("processing_status", "pending"),
            retry_count=int(row.get("retry_count") or 0),
            last_error=row.get("last_error"),
            retryable=bool(row.get("retryable", True)),
            content_id=UUID(str(content_id_raw)) if content_id_raw else None,
            content_format=meta.get("content_format", "unknown"),
            content_type=meta.get("content_type", "unknown"),
            pov_type=meta.get("pov_type", "unknown"),
            duration_seconds=meta.get("duration_seconds"),
            language=meta.get("language"),
            metadata_json=meta,
            error=row.get("error"),
            created_at=row.get("created_at"),
            processed_at=row.get("processed_at"),
        )

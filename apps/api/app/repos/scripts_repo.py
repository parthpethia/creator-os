from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.repos.supabase_client import RepositoryError, SupabaseRepoClient
from app.schemas.scripts import UploadedScriptOut


class ScriptsRepository:
    """Authoritative repository for ``uploaded_scripts`` (canonical analyzable content)."""

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    @staticmethod
    def _to_row(user_id: UUID, script: UploadedScriptOut) -> dict[str, Any]:
        return {
            "id": str(script.id),
            "user_id": str(user_id),
            "source_id": str(script.source_id) if script.source_id else None,
            "source_type": script.source_type,
            "file_name": script.file_name,
            "file_type": script.file_type,
            "storage_path": script.storage_path,
            "raw_text": script.raw_text,
            "normalized_text": script.normalized_text,
            "content_hash": script.content_hash,
            "title": script.title or script.file_name,
            "language": script.language,
            "content_format": script.content_format or "unknown",
            "content_type": script.content_type or "unknown",
            "pov_type": script.pov_type or "unknown",
            "duration_seconds": script.duration_seconds,
            "transcript_segments": script.transcript_segments,
            "understanding_json": script.understanding_json or {},
            "processing_version": script.processing_version,
            "metadata_json": script.metadata_json or {},
            "processing_status": script.processing_status,
            "script_word_count": script.script_word_count,
        }

    @staticmethod
    def _to_schema(row: dict[str, Any]) -> UploadedScriptOut:
        return UploadedScriptOut(
            id=row["id"],
            user_id=row["user_id"],
            source_id=row.get("source_id"),
            source_type=row["source_type"],
            file_name=row.get("file_name"),
            file_type=row.get("file_type"),
            storage_path=row.get("storage_path"),
            raw_text=row.get("raw_text"),
            normalized_text=row.get("normalized_text"),
            content_hash=row.get("content_hash"),
            title=row.get("title") or row.get("file_name"),
            language=row.get("language"),
            content_format=row.get("content_format") or "unknown",
            content_type=row.get("content_type") or "unknown",
            pov_type=row.get("pov_type") or "unknown",
            duration_seconds=row.get("duration_seconds"),
            transcript_segments=row.get("transcript_segments"),
            understanding_json=row.get("understanding_json") or {},
            processing_version=row.get("processing_version"),
            metadata_json=row.get("metadata_json") or {},
            processing_status=row.get("processing_status") or "ready",
            script_word_count=row.get("script_word_count") or 0,
            created_at=row.get("created_at") or datetime.now(timezone.utc),
            updated_at=row.get("updated_at") or row.get("created_at") or datetime.now(timezone.utc),
        )

    async def get_by_hash(self, user_id: UUID, content_hash: str) -> UploadedScriptOut | None:
        try:
            response = (
                self.db.client.table("uploaded_scripts")
                .select("*")
                .eq("user_id", str(user_id))
                .eq("content_hash", content_hash)
                .limit(1)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to look up uploaded script by hash")
            return self._to_schema(rows[0]) if rows else None
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to look up uploaded script by hash: {exc}") from exc

    async def get_by_id(self, user_id: UUID, script_id: UUID) -> UploadedScriptOut | None:
        try:
            response = (
                self.db.client.table("uploaded_scripts")
                .select("*")
                .eq("user_id", str(user_id))
                .eq("id", str(script_id))
                .limit(1)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to fetch uploaded script")
            return self._to_schema(rows[0]) if rows else None
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to fetch uploaded script: {exc}") from exc

    async def create_many(
        self,
        user_id: UUID,
        scripts: Sequence[UploadedScriptOut],
    ) -> list[UploadedScriptOut]:
        if not scripts:
            return []
        self.db.ensure_user_row(user_id=user_id)
        payload = [self._to_row(user_id=user_id, script=script) for script in scripts]
        try:
            response = self.db.client.table("uploaded_scripts").insert(payload).execute()
            rows = self.db.ensure_data(response, "Failed to create uploaded scripts")
            return [self._to_schema(row) for row in rows]
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to create uploaded scripts: {exc}") from exc

    async def update_understanding(
        self,
        user_id: UUID,
        content_id: UUID,
        updates: dict[str, Any],
    ) -> UploadedScriptOut:
        try:
            payload = dict(updates)
            payload["updated_at"] = datetime.now(timezone.utc).isoformat()
            response = (
                self.db.client.table("uploaded_scripts")
                .update(payload)
                .eq("user_id", str(user_id))
                .eq("id", str(content_id))
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to update content understanding")
            if not rows:
                raise RepositoryError(f"Uploaded content {content_id} not found for user {user_id}")
            return self._to_schema(rows[0])
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to update content understanding: {exc}") from exc

    async def list_by_user(
        self,
        user_id: UUID,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> list[UploadedScriptOut]:
        try:
            query = (
                self.db.client.table("uploaded_scripts")
                .select("*")
                .eq("user_id", str(user_id))
                .order("created_at", desc=False)
            )
            if offset > 0:
                query = query.range(offset, offset + limit - 1)
            else:
                query = query.limit(limit)
            response = query.execute()
            rows = self.db.ensure_data(response, "Failed to list uploaded scripts")
            return [self._to_schema(row) for row in rows]
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to list uploaded scripts: {exc}") from exc

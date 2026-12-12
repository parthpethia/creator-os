"""Repository for the ``creator_voice_embeddings`` table."""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from app.repos.supabase_client import RepositoryError, SupabaseRepoClient
from app.schemas.voice import EmbeddedChunk


class VoiceEmbeddingsRepository:
    """Authoritative CRUD operations on ``creator_voice_embeddings``."""

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    async def exists_for_content_version(
        self,
        user_id: UUID,
        content_id: UUID,
        processing_version: str,
    ) -> bool:
        try:
            response = (
                self.db.client.table("creator_voice_embeddings")
                .select("id", count="exact")
                .eq("user_id", str(user_id))
                .eq("content_id", str(content_id))
                .eq("processing_version", processing_version)
                .limit(1)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to check voice embedding idempotency")
            return len(rows) > 0
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to check voice embedding idempotency: {exc}") from exc

    async def delete_by_content_id(self, user_id: UUID, content_id: UUID) -> None:
        try:
            (
                self.db.client.table("creator_voice_embeddings")
                .delete()
                .eq("user_id", str(user_id))
                .eq("content_id", str(content_id))
                .execute()
            )
        except Exception as exc:
            raise RepositoryError(f"Failed to clean old voice chunks: {exc}") from exc

    async def insert_chunks(
        self,
        user_id: UUID,
        voice_id: UUID,
        chunks: list[EmbeddedChunk],
    ) -> int:
        if not chunks:
            return 0

        payload = []
        for chunk in chunks:
            row: dict[str, Any] = {
                "user_id": str(user_id),
                "voice_id": str(voice_id),
                "content_id": str(chunk.content_id) if chunk.content_id else None,
                "source_type": chunk.source_type,
                "chunk_type": chunk.chunk_type,
                "text_chunk": chunk.text_chunk,
                "embedding": str(chunk.embedding) if chunk.embedding else None,
                "token_count": chunk.token_count,
                "content_format": chunk.content_format,
                "language": chunk.language,
                "embedding_status": chunk.embedding_status,
                "embedding_model": chunk.embedding_model,
                "processing_version": chunk.processing_version,
                "metadata": json.dumps(chunk.metadata) if isinstance(chunk.metadata, dict) else chunk.metadata,
            }
            payload.append(row)

        try:
            response = (
                self.db.client.table("creator_voice_embeddings")
                .insert(payload)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to insert voice embeddings")
            return len(rows)
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to insert voice embeddings: {exc}") from exc

    async def fetch_all_chunks(
        self,
        user_id: UUID,
        voice_id: UUID,
        *,
        limit: int = 300,
    ) -> list[dict[str, Any]]:
        try:
            response = (
                self.db.client.table("creator_voice_embeddings")
                .select(
                    "id, content_id, text_chunk, chunk_type, embedding, token_count, "
                    "content_format, language, embedding_status, embedding_model, processing_version, metadata"
                )
                .eq("user_id", str(user_id))
                .eq("voice_id", str(voice_id))
                .limit(limit)
                .execute()
            )
            return self.db.ensure_data(response, "Failed to fetch voice chunks")
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to fetch voice chunks: {exc}") from exc

    async def count_by_user(self, user_id: UUID) -> int:
        try:
            response = (
                self.db.client.table("creator_voice_embeddings")
                .select("id", count="exact")
                .eq("user_id", str(user_id))
                .execute()
            )
            return response.count or 0
        except Exception as exc:
            raise RepositoryError(f"Failed to count voice chunks: {exc}") from exc

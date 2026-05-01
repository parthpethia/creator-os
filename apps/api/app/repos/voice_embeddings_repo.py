"""Repository for the ``creator_voice_embeddings`` table."""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from app.repos.supabase_client import RepositoryError, SupabaseRepoClient
from app.schemas.voice import EmbeddedChunk


class VoiceEmbeddingsRepository:
    """Batch insert operations on ``creator_voice_embeddings``."""

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    async def insert_chunks(
        self,
        user_id: UUID,
        voice_id: UUID,
        chunks: list[EmbeddedChunk],
    ) -> int:
        """Insert embedded chunks into the database.

        Returns the number of rows inserted.
        """
        if not chunks:
            return 0

        payload = [
            {
                "user_id": str(user_id),
                "voice_id": str(voice_id),
                "source_type": chunk.source_type,
                "chunk_type": chunk.chunk_type,
                "text_chunk": chunk.text_chunk,
                "embedding": str(chunk.embedding),  # pgvector expects text representation
                "token_count": chunk.token_count,
                "metadata": json.dumps(chunk.metadata) if isinstance(chunk.metadata, dict) else chunk.metadata,
            }
            for chunk in chunks
        ]

        response = (
            self.db.client.table("creator_voice_embeddings")
            .insert(payload)
            .execute()
        )
        rows = self.db.ensure_data(response, "Failed to insert voice embeddings")
        return len(rows)

    async def fetch_all_chunks(
        self,
        user_id: UUID,
        voice_id: UUID,
    ) -> list[dict]:
        """Fetch all voice chunks for a user+voice pair.

        App-side retrieval: we SELECT everything, then rank/filter
        in Python. This is MVP-safe for <500 chunks per user.
        When chunk volume grows, switch to pgvector RPC.
        """
        response = (
            self.db.client.table("creator_voice_embeddings")
            .select("id, text_chunk, chunk_type, embedding, token_count, metadata")
            .eq("user_id", str(user_id))
            .eq("voice_id", str(voice_id))
            .execute()
        )
        return self.db.ensure_data(response, "Failed to fetch voice chunks")

    async def count_by_user(self, user_id: UUID) -> int:
        """Count total chunks for a user (for prior_script_count metadata)."""
        response = (
            self.db.client.table("creator_voice_embeddings")
            .select("id", count="exact")
            .eq("user_id", str(user_id))
            .execute()
        )
        return response.count or 0

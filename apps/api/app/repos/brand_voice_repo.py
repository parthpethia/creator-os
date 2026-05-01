"""Repository for the ``brand_voices`` table."""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from app.repos.supabase_client import RepositoryError, SupabaseRepoClient
from app.schemas.voice import BrandVoiceOut


class BrandVoiceRepository:
    """CRUD operations on ``brand_voices``."""

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_jsonb(raw: Any) -> dict:
        if isinstance(raw, dict):
            return raw
        if isinstance(raw, str):
            try:
                parsed = json.loads(raw)
                return parsed if isinstance(parsed, dict) else {}
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}

    @staticmethod
    def _parse_text_array(raw: Any) -> list[str]:
        if isinstance(raw, list):
            return [str(v) for v in raw]
        return []

    def _to_schema(self, row: dict) -> BrandVoiceOut:
        return BrandVoiceOut(
            id=row["id"],
            user_id=row["user_id"],
            name=row.get("name", "Primary Voice"),
            tone_map=self._parse_jsonb(row.get("tone_map")),
            vocabulary=self._parse_text_array(row.get("vocabulary")),
            sentence_style=self._parse_jsonb(row.get("sentence_style")),
            sample_count=row.get("sample_count") or 0,
            is_default=row.get("is_default", False),
            created_at=row["created_at"],
            updated_at=row.get("updated_at", row["created_at"]),
        )

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    async def get_default(self, user_id: UUID) -> BrandVoiceOut | None:
        """Return the default brand voice for a user, or None."""
        response = (
            self.db.client.table("brand_voices")
            .select("*")
            .eq("user_id", str(user_id))
            .eq("is_default", True)
            .limit(1)
            .execute()
        )
        rows = self.db.ensure_data(response, "Failed to fetch default brand voice")
        if not rows:
            return None
        return self._to_schema(rows[0])

    async def create_default(self, user_id: UUID) -> BrandVoiceOut:
        """Create the initial default brand voice for a user."""
        self.db.ensure_user_row(user_id=user_id)
        payload = {
            "user_id": str(user_id),
            "name": "Primary Voice",
            "tone_map": json.dumps({}),
            "vocabulary": [],
            "sentence_style": json.dumps({}),
            "sample_count": 0,
            "is_default": True,
        }
        response = (
            self.db.client.table("brand_voices")
            .insert(payload)
            .execute()
        )
        rows = self.db.ensure_data(response, "Failed to create default brand voice")
        if not rows:
            raise RepositoryError("No rows returned after creating brand voice")
        return self._to_schema(rows[0])

    async def get_or_create_default(self, user_id: UUID) -> BrandVoiceOut:
        """Return existing default voice or create one."""
        existing = await self.get_default(user_id)
        if existing:
            return existing
        return await self.create_default(user_id)

    async def update_voice(
        self,
        voice_id: UUID,
        *,
        tone_map: dict,
        vocabulary: list[str],
        sentence_style: dict,
        sample_count: int,
    ) -> BrandVoiceOut:
        """Update the brand voice with merged analysis data."""
        payload = {
            "tone_map": json.dumps(tone_map),
            "vocabulary": vocabulary,
            "sentence_style": json.dumps(sentence_style),
            "sample_count": sample_count,
        }
        response = (
            self.db.client.table("brand_voices")
            .update(payload)
            .eq("id", str(voice_id))
            .execute()
        )
        rows = self.db.ensure_data(response, "Failed to update brand voice")
        if not rows:
            raise RepositoryError("No rows returned after updating brand voice")
        return self._to_schema(rows[0])

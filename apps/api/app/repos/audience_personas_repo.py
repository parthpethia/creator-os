"""Repository for the ``audience_personas`` table (Sprint 5).

Follows the BrandVoiceRepository pattern: single default persona per user,
JSONB packing for psychographics / content_prefs sub-fields.
"""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from app.repos.supabase_client import RepositoryError, SupabaseRepoClient
from app.schemas.audience import AudiencePersonaOut


class AudiencePersonasRepository:
    """CRUD operations on ``audience_personas``."""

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

    def _to_schema(self, row: dict) -> AudiencePersonaOut:
        """Unpack a database row into the flat AudiencePersonaOut schema."""
        psycho = self._parse_jsonb(row.get("psychographics"))
        prefs = self._parse_jsonb(row.get("content_prefs"))

        return AudiencePersonaOut(
            id=row["id"],
            user_id=row["user_id"],
            name=row.get("name", "Primary Audience"),
            sophistication_level=psycho.get("sophistication_level", "intermediate"),
            emotional_drivers=psycho.get("emotional_drivers", []),
            pain_points=self._parse_text_array(row.get("pain_points")),
            aspiration_themes=self._parse_text_array(row.get("goals")),
            cta_psychology=prefs.get("cta_psychology", {}),
            resonance_themes=prefs.get("resonance_themes", []),
            messaging_recommendations=prefs.get("messaging_recs", []),
            platforms=self._parse_text_array(row.get("platforms")),
            confidence_score=psycho.get("confidence_score", 0),
            is_hypothesis=bool(row.get("is_hypothesis", True)),
            inference_method=psycho.get("inference_method", "deterministic_content_signal"),
            creator_overrides=self._parse_jsonb(row.get("creator_overrides")),
            created_at=row["created_at"],
            updated_at=row.get("updated_at", row["created_at"]),
        )

    @staticmethod
    def _pack_psychographics(persona: AudiencePersonaOut) -> str:
        """Pack persona fields into the JSONB psychographics column."""
        return json.dumps({
            "sophistication_level": persona.sophistication_level,
            "emotional_drivers": persona.emotional_drivers,
            "confidence_score": persona.confidence_score,
            "inference_method": getattr(persona, "inference_method", "deterministic_content_signal"),
        })

    @staticmethod
    def _pack_content_prefs(persona: AudiencePersonaOut) -> str:
        """Pack persona fields into the JSONB content_prefs column."""
        return json.dumps({
            "cta_psychology": persona.cta_psychology,
            "resonance_themes": persona.resonance_themes,
            "messaging_recs": persona.messaging_recommendations,
        })

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    async def get_default(self, user_id: UUID) -> AudiencePersonaOut | None:
        """Return the default audience persona for a user, or None."""
        response = (
            self.db.client.table("audience_personas")
            .select("*")
            .eq("user_id", str(user_id))
            .eq("is_default", True)
            .limit(1)
            .execute()
        )
        rows = self.db.ensure_data(response, "Failed to fetch default audience persona")
        if not rows:
            return None
        return self._to_schema(rows[0])

    async def upsert_default(
        self,
        user_id: UUID,
        persona: AudiencePersonaOut,
    ) -> AudiencePersonaOut:
        """Create or update the default audience persona for a user."""
        self.db.ensure_user_row(user_id=user_id)
        payload = {
            "user_id": str(user_id),
            "name": persona.name,
            "psychographics": self._pack_psychographics(persona),
            "pain_points": persona.pain_points,
            "goals": persona.aspiration_themes,
            "content_prefs": self._pack_content_prefs(persona),
            "platforms": persona.platforms,
            "is_default": True,
            "is_hypothesis": getattr(persona, "is_hypothesis", True),
            "creator_overrides": getattr(persona, "creator_overrides", {}),
        }
        response = (
            self.db.client.table("audience_personas")
            .upsert(payload, on_conflict="user_id")
            .execute()
        )
        rows = self.db.ensure_data(response, "Failed to upsert audience persona")
        if not rows:
            raise RepositoryError("No rows returned after upserting audience persona")
        return self._to_schema(rows[0])

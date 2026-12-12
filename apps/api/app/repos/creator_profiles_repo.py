from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.repos.supabase_client import RepositoryError, SupabaseRepoClient
from app.schemas.dna import CreatorProfileOut


class CreatorProfilesRepository:
    """Authoritative repository for ``creator_profiles`` and ``creator_dna_versions``."""

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    @staticmethod
    def _pack_tone_summary(profile: CreatorProfileOut) -> str:
        return json.dumps(
            {
                "tone": profile.tone,
                "hook_style_patterns": profile.hook_style_patterns,
                "content_pillars": profile.content_pillars,
                "strategic_strengths": profile.strategic_strengths,
                "opportunity_gaps": profile.opportunity_gaps,
                "creator_rules_summary": profile.creator_rules_summary,
                "brand_rules": getattr(profile, "brand_rules", []),
                "avoid_words": getattr(profile, "avoid_words", []),
                "preferred_words": getattr(profile, "preferred_words", []),
                "generation_source": getattr(profile, "generation_source", "live"),
            }
        )

    @staticmethod
    def _unpack_tone_summary(raw: str | None) -> dict[str, Any]:
        if not raw:
            return {}
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}

    def _to_schema(self, row: dict[str, Any]) -> CreatorProfileOut:
        extra = self._unpack_tone_summary(row.get("tone_summary"))
        dna_json = row.get("dna_json") or {}
        if isinstance(dna_json, str):
            try:
                dna_json = json.loads(dna_json)
            except json.JSONDecodeError:
                dna_json = {}
        if not isinstance(dna_json, dict):
            dna_json = {}

        now_iso = datetime.now(timezone.utc).isoformat()
        return CreatorProfileOut(
            id=row["id"],
            user_id=row["user_id"],
            tone=extra.get("tone") or row.get("tone_summary") or "Unknown",
            hook_style=row.get("hook_style") or "Unknown",
            hook_style_patterns=extra.get("hook_style_patterns") or [],
            pacing=row.get("pacing_style") or "Unknown",
            cta_style=row.get("cta_behavior") or "Unknown",
            content_pillars=extra.get("content_pillars") or [],
            strategic_strengths=extra.get("strategic_strengths") or [],
            opportunity_gaps=extra.get("opportunity_gaps") or [],
            creator_rules_summary=extra.get("creator_rules_summary") or [],
            brand_rules=extra.get("brand_rules") or [],
            avoid_words=extra.get("avoid_words") or [],
            preferred_words=extra.get("preferred_words") or [],
            confidence_score=row.get("dna_confidence_score") or 0,
            profile_version=row.get("profile_version") or 1,
            generation_source=extra.get("generation_source") or "live",
            preferred_content_style=row.get("preferred_content_style") or row.get("content_style"),
            input_fingerprint=row.get("input_fingerprint"),
            analysis_version=row.get("analysis_version"),
            dna_json=dna_json,
            format_dna=dict(dna_json.get("format_dna") or {}),
            field_provenance=dict(dna_json.get("provenance") or {}),
            confidence_breakdown=dict(dna_json.get("confidence_breakdown") or {}),
            analysis_meta=dict(dna_json.get("analysis_meta") or {}),
            created_at=row.get("created_at") or now_iso,
            updated_at=row.get("updated_at") or row.get("created_at") or now_iso,
        )

    async def save_new_version(
        self,
        user_id: UUID,
        profile: CreatorProfileOut,
        *,
        change_reason: str | None = None,
        source_count: int = 0,
    ) -> CreatorProfileOut:
        self.db.ensure_user_row(user_id=user_id)
        u_key = str(user_id)

        try:
            ver_res = (
                self.db.client.table("creator_dna_versions")
                .select("version")
                .eq("user_id", u_key)
                .order("version", desc=True)
                .limit(1)
                .execute()
            )
            ver_rows = self.db.ensure_data(ver_res, "Failed to query creator DNA version history")
            next_version = int(ver_rows[0].get("version", 0)) + 1 if ver_rows else 1
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to query creator DNA version history: {exc}") from exc

        profile.profile_version = next_version
        now_str = datetime.now(timezone.utc).isoformat()
        ver_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{u_key}_dna_ver_{next_version}_{now_str}"))
        pref_style = profile.preferred_content_style or "mixed"

        dna_json = profile.dna_json or {}
        provenance_json = dna_json.get("provenance", {}) if isinstance(dna_json, dict) else {}

        dna_ver_payload = {
            "id": ver_id,
            "user_id": u_key,
            "version": next_version,
            "tone": profile.tone,
            "voice": profile.tone,
            "content_pillars": profile.content_pillars,
            "hook_patterns": profile.hook_style_patterns,
            "pacing": profile.pacing,
            "cta_patterns": [profile.cta_style] if profile.cta_style else [],
            "audience": (
                dna_json.get("identity", {}).get("target_audience")
                if isinstance(dna_json, dict) and isinstance(dna_json.get("identity"), dict)
                else None
            ) or "Unknown",
            "brand_rules": getattr(profile, "brand_rules", []),
            "avoid_words": getattr(profile, "avoid_words", []),
            "preferred_words": getattr(profile, "preferred_words", []),
            "confidence": min(100, max(0, profile.confidence_score)),
            "source_count": source_count,
            "dna_json": dna_json,
            "input_fingerprint": profile.input_fingerprint,
            "analysis_version": profile.analysis_version,
            "provenance_json": provenance_json,
            "change_reason": change_reason or "DNA analysis update",
            "created_at": now_str,
        }

        try:
            ver_insert = self.db.client.table("creator_dna_versions").insert(dna_ver_payload).execute()
            self.db.ensure_data(ver_insert, "Failed to insert creator DNA version")
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to insert creator DNA version: {exc}") from exc

        payload = {
            "user_id": u_key,
            "content_style": pref_style,
            "preferred_content_style": pref_style,
            "tone_summary": self._pack_tone_summary(profile),
            "hook_style": profile.hook_style,
            "pacing_style": profile.pacing,
            "cta_behavior": profile.cta_style,
            "dna_confidence_score": min(100, max(0, profile.confidence_score)),
            "profile_version": next_version,
            "dna_json": dna_json,
            "input_fingerprint": profile.input_fingerprint,
            "analysis_version": profile.analysis_version,
        }

        try:
            response = (
                self.db.client.table("creator_profiles")
                .upsert(payload, on_conflict="user_id")
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to upsert creator profile")
            saved_schema = self._to_schema(rows[0])
            saved_schema.profile_version = next_version
            return saved_schema
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to upsert creator profile: {exc}") from exc

    async def upsert(
        self,
        user_id: UUID,
        profile: CreatorProfileOut,
        *,
        change_reason: str | None = None,
        source_count: int = 0,
    ) -> CreatorProfileOut:
        return await self.save_new_version(
            user_id=user_id,
            profile=profile,
            change_reason=change_reason,
            source_count=source_count,
        )

    async def list_versions(self, user_id: UUID) -> list[dict[str, Any]]:
        try:
            response = (
                self.db.client.table("creator_dna_versions")
                .select("*")
                .eq("user_id", str(user_id))
                .order("version", desc=False)
                .execute()
            )
            return self.db.ensure_data(response, "Failed to fetch DNA versions")
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to fetch DNA versions: {exc}") from exc

    async def get_version(self, user_id: UUID, version: int) -> CreatorProfileOut | None:
        try:
            response = (
                self.db.client.table("creator_dna_versions")
                .select("*")
                .eq("user_id", str(user_id))
                .eq("version", version)
                .limit(1)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to fetch DNA version")
            if not rows:
                return None
            row = rows[0]
            now_iso = datetime.now(timezone.utc).isoformat()
            dna_json = row.get("dna_json") or {}
            tone_str = row.get("tone") or "Unknown"
            pillars = row.get("content_pillars") or []
            hook_patterns = row.get("hook_patterns") or []
            cta_patterns = row.get("cta_patterns") or []
            packed = json.dumps(
                {
                    "tone": tone_str,
                    "hook_style_patterns": hook_patterns,
                    "content_pillars": pillars,
                    "strategic_strengths": (
                        dna_json.get("strengths", []) if isinstance(dna_json, dict) else []
                    ),
                    "opportunity_gaps": (
                        dna_json.get("opportunities", []) if isinstance(dna_json, dict) else []
                    ),
                    "creator_rules_summary": [],
                    "brand_rules": row.get("brand_rules") or [],
                    "avoid_words": row.get("avoid_words") or [],
                    "preferred_words": row.get("preferred_words") or [],
                }
            )
            profile_payload = {
                "id": row.get("id"),
                "user_id": row.get("user_id"),
                "tone_summary": packed,
                "hook_style": hook_patterns[0] if hook_patterns else "Unknown",
                "pacing_style": row.get("pacing") or "Unknown",
                "cta_behavior": cta_patterns[0] if cta_patterns else "Unknown",
                "dna_confidence_score": row.get("confidence", 0),
                "profile_version": row.get("version", version),
                "dna_json": dna_json,
                "input_fingerprint": row.get("input_fingerprint"),
                "analysis_version": row.get("analysis_version"),
                "created_at": row.get("created_at") or now_iso,
                "updated_at": row.get("created_at") or now_iso,
            }
            return self._to_schema(profile_payload)
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to fetch DNA version: {exc}") from exc

    async def get_by_user(self, user_id: UUID) -> CreatorProfileOut | None:
        try:
            response = (
                self.db.client.table("creator_profiles")
                .select("*")
                .eq("user_id", str(user_id))
                .order("updated_at", desc=True)
                .limit(1)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to fetch creator profile")
            return self._to_schema(rows[0]) if rows else None
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to fetch creator profile: {exc}") from exc

    async def get_latest(self, user_id: UUID) -> CreatorProfileOut | None:
        return await self.get_by_user(user_id=user_id)

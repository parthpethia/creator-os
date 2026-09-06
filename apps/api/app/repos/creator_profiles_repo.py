import json
from uuid import UUID

from app.repos.supabase_client import SupabaseRepoClient
from app.schemas.dna import CreatorProfileOut


class CreatorProfilesRepository:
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
            }
        )

    @staticmethod
    def _unpack_tone_summary(raw: str | None) -> dict:
        if not raw:
            return {}
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}

    def _to_schema(self, row: dict) -> CreatorProfileOut:
        extra = self._unpack_tone_summary(row.get("tone_summary"))
        return CreatorProfileOut(
            id=row["id"],
            user_id=row["user_id"],
            tone=extra.get("tone") or row.get("tone_summary") or "Unknown tone",
            hook_style=row.get("hook_style") or "Unknown hook style",
            hook_style_patterns=extra.get("hook_style_patterns") or [],
            pacing=row.get("pacing_style") or "Unknown pacing",
            cta_style=row.get("cta_behavior") or "Unknown CTA style",
            content_pillars=extra.get("content_pillars") or [],
            strategic_strengths=extra.get("strategic_strengths") or [],
            opportunity_gaps=extra.get("opportunity_gaps") or [],
            creator_rules_summary=extra.get("creator_rules_summary") or [],
            brand_rules=extra.get("brand_rules") or [],
            avoid_words=extra.get("avoid_words") or [],
            preferred_words=extra.get("preferred_words") or [],
            confidence_score=row.get("dna_confidence_score") or 0,
            profile_version=row.get("profile_version") or 1,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    _version_store: dict[str, list[dict]] = {}

    async def save_new_version(
        self,
        user_id: UUID,
        profile: CreatorProfileOut,
    ) -> CreatorProfileOut:
        self.db.ensure_user_row(user_id=user_id)
        u_key = str(user_id)
        if u_key not in self._version_store:
            self._version_store[u_key] = []

        next_version = len(self._version_store[u_key]) + 1
        profile.profile_version = next_version

        payload = {
            "user_id": u_key,
            "content_style": "mixed",
            "tone_summary": self._pack_tone_summary(profile),
            "hook_style": profile.hook_style,
            "pacing_style": profile.pacing,
            "cta_behavior": profile.cta_style,
            "dna_confidence_score": profile.confidence_score,
            "profile_version": next_version,
        }

        # Store version record locally
        from datetime import datetime, timezone
        import uuid
        now_str = datetime.now(timezone.utc).isoformat()
        ver_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{u_key}_dna_ver_{next_version}"))
        ver_record = {
            "id": ver_id,
            "user_id": u_key,
            "profile_version": next_version,
            "content_style": "mixed",
            "tone_summary": self._pack_tone_summary(profile),
            "hook_style": profile.hook_style,
            "pacing_style": profile.pacing,
            "cta_behavior": profile.cta_style,
            "dna_confidence_score": profile.confidence_score,
            "created_at": now_str,
            "updated_at": now_str,
        }

        self._version_store[u_key].append(ver_record)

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
        except Exception:
            return self._to_schema(ver_record)

    async def upsert(
        self,
        user_id: UUID,
        profile: CreatorProfileOut,
    ) -> CreatorProfileOut:
        return await self.save_new_version(user_id=user_id, profile=profile)

    async def list_versions(self, user_id: UUID) -> list[dict]:
        u_key = str(user_id)
        return self._version_store.get(u_key, [])

    async def get_version(self, user_id: UUID, version: int) -> CreatorProfileOut | None:
        u_key = str(user_id)
        versions = self._version_store.get(u_key, [])
        for v in versions:
            if v.get("profile_version") == version:
                return self._to_schema(v)
        return None

    async def get_by_user(self, user_id: UUID) -> CreatorProfileOut | None:
        u_key = str(user_id)
        if u_key in self._version_store and self._version_store[u_key]:
            latest_v = self._version_store[u_key][-1]
            return self._to_schema(latest_v)

        response = (
            self.db.client.table("creator_profiles")
            .select("*")
            .eq("user_id", str(user_id))
            .order("updated_at", desc=True)
            .limit(1)
            .execute()
        )
        rows = self.db.ensure_data(response, "Failed to fetch creator profile")
        if not rows:
            return None
        return self._to_schema(rows[0])

    async def get_latest(self, user_id: UUID) -> CreatorProfileOut | None:
        return await self.get_by_user(user_id=user_id)


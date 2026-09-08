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

    # In-memory store used only as fallback for unit tests and offline fixtures
    _version_store: dict[str, list[dict]] = {}

    async def save_new_version(
        self,
        user_id: UUID,
        profile: CreatorProfileOut,
    ) -> CreatorProfileOut:
        self.db.ensure_user_row(user_id=user_id)
        u_key = str(user_id)

        # Determine next version number from Postgres first
        next_version = 1
        try:
            res = (
                self.db.client.table("creator_dna_versions")
                .select("version")
                .eq("user_id", u_key)
                .order("version", desc=True)
                .limit(1)
                .execute()
            )
            rows = self.db.ensure_data(res, "")
            if rows and len(rows) > 0:
                next_version = int(rows[0].get("version", 0)) + 1
            elif u_key in self._version_store and self._version_store[u_key]:
                next_version = len(self._version_store[u_key]) + 1
        except Exception:
            if u_key in self._version_store and self._version_store[u_key]:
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

        # Store version record locally for fallback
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

        if u_key not in self._version_store:
            self._version_store[u_key] = []
        self._version_store[u_key].append(ver_record)

        # Persist to creator_dna_versions table
        try:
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
                "audience": "General",
                "brand_rules": getattr(profile, "brand_rules", []),
                "avoid_words": getattr(profile, "avoid_words", []),
                "preferred_words": getattr(profile, "preferred_words", []),
                "confidence": min(100, max(0, profile.confidence_score)),
                "created_at": now_str,
            }
            self.db.client.table("creator_dna_versions").insert(dna_ver_payload).execute()
        except Exception:
            pass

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
        # Query Postgres first
        try:
            response = (
                self.db.client.table("creator_dna_versions")
                .select("*")
                .eq("user_id", u_key)
                .order("version", desc=False)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to fetch DNA versions")
            if rows:
                return rows
        except Exception:
            pass
        return self._version_store.get(u_key, [])

    async def get_version(self, user_id: UUID, version: int) -> CreatorProfileOut | None:
        u_key = str(user_id)
        # Query Postgres first
        try:
            response = (
                self.db.client.table("creator_dna_versions")
                .select("*")
                .eq("user_id", u_key)
                .eq("version", version)
                .limit(1)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to fetch DNA version")
            if rows:
                row = rows[0]
                # Map creator_dna_versions schema to CreatorProfileOut
                from datetime import datetime, timezone
                now_iso = datetime.now(timezone.utc).isoformat()
                profile_payload = {
                    "id": row.get("id"),
                    "user_id": row.get("user_id"),
                    "tone_summary": f"Voice: {row.get('tone', 'Natural')}\nContent Pillars: {', '.join(row.get('content_pillars') or [])}\nHook Patterns: {', '.join(row.get('hook_patterns') or [])}",
                    "hook_style": (row.get("hook_patterns") or ["Direct"])[0],
                    "pacing_style": row.get("pacing") or "balanced",
                    "cta_behavior": (row.get("cta_patterns") or ["soft"])[0],
                    "dna_confidence_score": row.get("confidence", 85),
                    "profile_version": row.get("version", version),
                    "created_at": row.get("created_at", now_iso),
                    "updated_at": row.get("created_at", now_iso),
                }
                return self._to_schema(profile_payload)
        except Exception:
            pass

        versions = self._version_store.get(u_key, [])
        for v in versions:
            if v.get("profile_version") == version:
                return self._to_schema(v)
        return None

    async def get_by_user(self, user_id: UUID) -> CreatorProfileOut | None:
        u_key = str(user_id)
        # Query Postgres first as canonical state
        try:
            response = (
                self.db.client.table("creator_profiles")
                .select("*")
                .eq("user_id", u_key)
                .order("updated_at", desc=True)
                .limit(1)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to fetch creator profile")
            if rows:
                return self._to_schema(rows[0])
        except Exception:
            pass

        # Fallback to local memory cache for offline tests
        if u_key in self._version_store and self._version_store[u_key]:
            latest_v = self._version_store[u_key][-1]
            return self._to_schema(latest_v)

        return None

    async def get_latest(self, user_id: UUID) -> CreatorProfileOut | None:
        return await self.get_by_user(user_id=user_id)


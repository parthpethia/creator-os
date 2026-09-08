from __future__ import annotations

import json
from uuid import UUID

from app.repos.supabase_client import SupabaseRepoClient
from app.schemas.scripts import GeneratedScriptOut


class GeneratedScriptsRepository:
    _in_memory_store: dict[str, GeneratedScriptOut] = {}

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    async def get_by_id(self, script_id: UUID, user_id: UUID) -> GeneratedScriptOut | None:
        s_key = str(script_id)
        if s_key in self._in_memory_store:
            script = self._in_memory_store[s_key]
            if str(script.user_id) == str(user_id):
                return script

        try:
            res = (
                self.db.client.table("generated_scripts")
                .select("*")
                .eq("id", str(script_id))
                .eq("user_id", str(user_id))
                .execute()
            )
            rows = res.data or []
            if rows:
                return self._to_schema(rows[0])
        except Exception:
            pass
        return self._in_memory_store.get(s_key)

    async def create(self, user_id: UUID, script: GeneratedScriptOut) -> GeneratedScriptOut:
        s_key = str(script.id)
        self._in_memory_store[s_key] = script

        self.db.ensure_user_row(user_id=user_id)
        payload = self._to_row(user_id=user_id, script=script, status="draft")
        try:
            response = self.db.client.table("generated_scripts").insert(payload).execute()
            rows = self.db.ensure_data(response, "Failed to create generated script")
            return self._to_schema(rows[0])
        except Exception:
            return script

    async def list_latest_by_user(self, user_id: UUID, limit: int = 10) -> list[Any]:
        u_key = str(user_id)
        mem_matches = []
        for val in self._in_memory_store.values():
            items = val if isinstance(val, list) else [val]
            for s in items:
                s_uid = str(getattr(s, "user_id", s.get("user_id") if isinstance(s, dict) else ""))
                if s_uid == u_key:
                    mem_matches.append(s)
        if mem_matches:
            return mem_matches[:limit]

        try:
            response = (
                self.db.client.table("generated_scripts")
                .select("*")
                .eq("user_id", str(user_id))
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to list latest generated scripts")
            return [self._to_schema(row) for row in rows]
        except Exception:
            return mem_matches[:limit]

    async def list_by_user(self, user_id: UUID, limit: int = 100) -> list[Any]:
        return await self.list_latest_by_user(user_id=user_id, limit=limit)

    async def save_draft(self, user_id: UUID, script: GeneratedScriptOut) -> GeneratedScriptOut:
        s_key = str(script.id)
        self._in_memory_store[s_key] = script

        self.db.ensure_user_row(user_id=user_id)
        payload = self._to_row(user_id=user_id, script=script, status="draft")
        try:
            response = (
                self.db.client.table("generated_scripts")
                .upsert(payload, on_conflict="id")
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to save generated script draft")
            return self._to_schema(rows[0])
        except Exception:
            return script

    async def mark_published(self, user_id: UUID, script_id: UUID, export_payload: dict | None = None) -> GeneratedScriptOut:
        return await self.publish(user_id=user_id, script_id=script_id)

    async def publish(self, user_id: UUID, script_id: UUID) -> GeneratedScriptOut:
        from datetime import datetime, timezone
        s_key = str(script_id)
        if s_key in self._in_memory_store:
            script = self._in_memory_store[s_key]
            script.is_published = True
            script.published_at = datetime.now(timezone.utc)
            script.generation_status = "exported"

        self.db.ensure_user_row(user_id=user_id)
        try:
            response = (
                self.db.client.table("generated_scripts")
                .update({
                    "is_published": True,
                    "published_at": datetime.now(timezone.utc).isoformat(),
                    "generation_status": "exported"
                })
                .eq("id", str(script_id))
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to publish generated script")
            return self._to_schema(rows[0])
        except Exception:
            if s_key in self._in_memory_store:
                return self._in_memory_store[s_key]
            raise


    @staticmethod
    def _to_row(user_id: UUID, script: GeneratedScriptOut, status: str = "draft") -> dict:
        structure_json = dict(script.structure_json)
        structure_json["_creator_notes"] = script.creator_notes
        structure_json["_export_payload"] = script.export_payload
        # Sprint 4: Voice intelligence + trace metadata.
        structure_json["_voice_intelligence"] = {
            "voice_confidence_used": script.voice_confidence_used,
            "prior_script_count": script.prior_script_count,
            "retrieved_chunk_count": script.retrieved_chunk_count,
            "dominant_tone_used": script.dominant_tone_used,
            "top_patterns_used": script.top_patterns_used,
            "voice_context_enabled": script.voice_context_enabled,
            # Upgrade 12: strength label
            "retrieval_strength": script.retrieval_strength,
            # Upgrade 13: disabled reason
            "voice_disabled_reason": script.voice_disabled_reason,
            # Upgrade 15: comparison metadata
            "primary_pattern": "",
            "secondary_pattern": "",
        }
        # Sprint 6: Performance intelligence
        structure_json["_performance_intelligence"] = {
            "performance_confidence": script.performance_confidence,
            "best_performing_pattern_used": script.best_performing_pattern_used,
        }
        return {
            "id": str(script.id),
            "user_id": str(user_id),
            "idea_id": str(script.idea_id) if script.idea_id else None,
            "format": script.selected_format,
            "title": script.title,
            "hook": script.hook,
            "body": script.body,
            "cta": script.cta,
            "structure_json": structure_json,
            "tone_match_score": script.tone_match_score,
            "hook_match_score": script.hook_match_score,
            "strategic_alignment_score": script.strategic_alignment_score,
            "generation_status": status,
            "is_published": script.is_published,
            "published_at": script.published_at.isoformat() if script.published_at else None,
        }

    @staticmethod
    def _parse_structure(structure_json: object) -> tuple[dict[str, list[str]], list[str], dict[str, str]]:
        if isinstance(structure_json, str):
            try:
                structure = json.loads(structure_json)
            except json.JSONDecodeError:
                structure = {}
        elif isinstance(structure_json, dict):
            structure = dict(structure_json)
        else:
            structure = {}

        creator_notes_raw = structure.pop("_creator_notes", [])
        if isinstance(creator_notes_raw, list):
            creator_notes = [str(item) for item in creator_notes_raw]
        else:
            creator_notes = []
        export_payload = structure.pop("_export_payload", {})
        if not isinstance(export_payload, dict):
            export_payload = {}
        filtered_structure: dict[str, list[str]] = {}
        for key, value in structure.items():
            if isinstance(value, list):
                filtered_structure[key] = [str(item) for item in value]
        return filtered_structure, creator_notes, {str(k): str(v) for k, v in export_payload.items()}

    def _to_schema(self, row: dict) -> GeneratedScriptOut:
        structure, creator_notes, export_payload = self._parse_structure(row.get("structure_json"))

        # Sprint 4: Read voice intelligence from structure_json.
        raw_structure = row.get("structure_json")
        if isinstance(raw_structure, str):
            try:
                raw_structure = json.loads(raw_structure)
            except (json.JSONDecodeError, TypeError):
                raw_structure = {}
        elif not isinstance(raw_structure, dict):
            raw_structure = {}
        vi = raw_structure.get("_voice_intelligence", {})
        if not isinstance(vi, dict):
            vi = {}

        # Sprint 6: Performance intelligence
        pi = raw_structure.get("_performance_intelligence", {})
        if not isinstance(pi, dict):
            pi = {}

        return GeneratedScriptOut(
            id=row["id"],
            user_id=row["user_id"],
            idea_id=row.get("idea_id"),
            selected_format=row["format"],
            title=row.get("title") or "",
            hook=row.get("hook") or "",
            body=row.get("body") or "",
            cta=row.get("cta") or "",
            structure_json=structure,
            creator_notes=creator_notes,
            voice_match_score=min(
                100,
                int(
                    (
                        (row.get("tone_match_score") or 0)
                        + (row.get("hook_match_score") or 0)
                        + (row.get("strategic_alignment_score") or 0)
                    )
                    / 3
                ),
            ),
            tone_match_score=row.get("tone_match_score") or 0,
            hook_match_score=row.get("hook_match_score") or 0,
            strategic_alignment_score=row.get("strategic_alignment_score") or 0,
            export_payload=export_payload,
            generation_status=row.get("generation_status") or "draft",
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            # Sprint 4: Voice intelligence metadata (safe defaults for old rows).
            voice_confidence_used=vi.get("voice_confidence_used", 0),
            prior_script_count=vi.get("prior_script_count", 0),
            retrieved_chunk_count=vi.get("retrieved_chunk_count", 0),
            dominant_tone_used=vi.get("dominant_tone_used", ""),
            top_patterns_used=vi.get("top_patterns_used", []),
            voice_context_enabled=vi.get("voice_context_enabled", True),
            retrieval_strength=vi.get("retrieval_strength", ""),
            voice_disabled_reason=vi.get("voice_disabled_reason", ""),
            is_published=row.get("is_published", False),
            published_at=row.get("published_at"),
            performance_confidence=pi.get("performance_confidence", 0),
            best_performing_pattern_used=pi.get("best_performing_pattern_used", ""),
        )





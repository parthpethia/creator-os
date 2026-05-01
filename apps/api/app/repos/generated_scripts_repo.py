from __future__ import annotations

import json
from uuid import UUID

from app.repos.supabase_client import SupabaseRepoClient
from app.schemas.scripts import GeneratedScriptOut


class GeneratedScriptsRepository:
    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    @staticmethod
    def _to_row(user_id: UUID, script: GeneratedScriptOut, status: str = "draft") -> dict:
        structure_json = dict(script.structure_json)
        structure_json["_creator_notes"] = script.creator_notes
        structure_json["_export_payload"] = script.export_payload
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
        )

    async def create(self, user_id: UUID, script: GeneratedScriptOut) -> GeneratedScriptOut:
        self.db.ensure_user_row(user_id=user_id)
        payload = self._to_row(user_id=user_id, script=script, status="draft")
        response = self.db.client.table("generated_scripts").insert(payload).execute()
        rows = self.db.ensure_data(response, "Failed to create generated script")
        return self._to_schema(rows[0])

    async def list_latest_by_user(self, user_id: UUID, limit: int = 10) -> list[GeneratedScriptOut]:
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

    async def save_draft(self, user_id: UUID, script: GeneratedScriptOut) -> GeneratedScriptOut:
        self.db.ensure_user_row(user_id=user_id)
        payload = self._to_row(user_id=user_id, script=script, status="draft")
        response = (
            self.db.client.table("generated_scripts")
            .upsert(payload, on_conflict="id")
            .execute()
        )
        rows = self.db.ensure_data(response, "Failed to save generated script draft")
        return self._to_schema(rows[0])

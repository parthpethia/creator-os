from __future__ import annotations

import logging
from uuid import UUID
from datetime import datetime, timezone

from app.repos.supabase_client import SupabaseRepoClient
from app.schemas.workspace import WorkspaceStateOut, WorkspaceStateUpdateIn

logger = logging.getLogger(__name__)


class WorkspaceRepository:
    _in_memory_store: dict[str, WorkspaceStateOut] = {}

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    async def get_by_user_id(self, user_id: UUID) -> WorkspaceStateOut:
        u_key = str(user_id)
        if u_key in self._in_memory_store:
            return self._in_memory_store[u_key]

        try:
            self.db.ensure_user_row(user_id=user_id)
            res = (
                self.db.client.table("workspace_state")
                .select("*")
                .eq("user_id", u_key)
                .execute()
            )
            rows = res.data or []
            if rows:
                state = self._to_schema(rows[0])
                self._in_memory_store[u_key] = state
                return state

            # Create default workspace state row
            default_row = {
                "user_id": u_key,
                "onboarding_status": "not_started",
                "profile_complete": False,
                "platform_connected": False,
                "corpus_ready": False,
                "dna_status": "pending",
                "dna_version": 0,
                "first_ideas_generated": False,
                "first_script_created": False,
            }
            insert_res = self.db.client.table("workspace_state").insert(default_row).execute()
            if insert_res.data:
                state = self._to_schema(insert_res.data[0])
                self._in_memory_store[u_key] = state
                return state
        except Exception as exc:
            logger.debug("Database read failed for workspace_state, using in-memory: %s", exc)

        default_state = WorkspaceStateOut(user_id=user_id)
        self._in_memory_store[u_key] = default_state
        return default_state

    async def update_state(self, user_id: UUID, updates: WorkspaceStateUpdateIn) -> WorkspaceStateOut:
        current = await self.get_by_user_id(user_id)
        u_key = str(user_id)

        update_dict = updates.model_dump(exclude_unset=True)
        if not update_dict:
            return current

        # Apply to in-memory model
        current_data = current.model_dump()
        current_data.update(update_dict)
        current_data["updated_at"] = datetime.now(timezone.utc)
        updated_state = WorkspaceStateOut(**current_data)
        self._in_memory_store[u_key] = updated_state

        try:
            self.db.ensure_user_row(user_id=user_id)
            update_payload = {k: v for k, v in update_dict.items() if v is not None}
            update_payload["updated_at"] = datetime.now(timezone.utc).isoformat()
            res = (
                self.db.client.table("workspace_state")
                .upsert({"user_id": u_key, **update_payload}, on_conflict="user_id")
                .execute()
            )
            if res.data:
                return self._to_schema(res.data[0])
        except Exception as exc:
            logger.debug("Database update failed for workspace_state, retained in memory: %s", exc)

        return updated_state

    @staticmethod
    def _to_schema(row: dict) -> WorkspaceStateOut:
        return WorkspaceStateOut(
            user_id=UUID(row["user_id"]),
            onboarding_status=row.get("onboarding_status", "not_started"),
            profile_complete=bool(row.get("profile_complete", False)),
            platform_connected=bool(row.get("platform_connected", False)),
            corpus_ready=bool(row.get("corpus_ready", False)),
            dna_status=row.get("dna_status", "pending"),
            dna_version=int(row.get("dna_version", 0)),
            first_ideas_generated=bool(row.get("first_ideas_generated", False)),
            first_script_created=bool(row.get("first_script_created", False)),
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )

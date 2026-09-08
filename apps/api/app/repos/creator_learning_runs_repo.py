import uuid
from datetime import datetime, timezone
from uuid import UUID
from typing import Any

from app.repos.supabase_client import SupabaseRepoClient


class CreatorLearningRunsRepository:
    _in_memory_store: dict[str, list[dict[str, Any]]] = {}

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    @classmethod
    def clear_memory_store(cls) -> None:
        cls._in_memory_store.clear()

    async def start_run(self, user_id: UUID) -> dict[str, Any]:
        self.db.ensure_user_row(user_id=user_id)
        u_key = str(user_id)
        if u_key not in self._in_memory_store:
            self._in_memory_store[u_key] = []

        now_str = datetime.now(timezone.utc).isoformat()
        rec_id = str(uuid.uuid4())
        record = {
            "id": rec_id,
            "user_id": u_key,
            "started_at": now_str,
            "completed_at": None,
            "observations_processed": 0,
            "patterns_created": 0,
            "patterns_updated": 0,
            "proposals_created": 0,
            "status": "RUNNING",
            "error_message": None,
        }

        self._in_memory_store[u_key].append(record)

        try:
            response = self.db.client.table("creator_learning_runs").insert(record).execute()
            rows = self.db.ensure_data(response, "Failed to start learning run")
            return rows[0]
        except Exception:
            return record

    async def complete_run(
        self,
        user_id: UUID,
        run_id: UUID | str,
        observations_processed: int,
        patterns_created: int,
        patterns_updated: int,
        proposals_created: int,
        status: str = "COMPLETED",
        error_message: str | None = None,
    ) -> dict[str, Any] | None:
        u_key = str(user_id)
        rid = str(run_id)
        now_str = datetime.now(timezone.utc).isoformat()

        update_payload = {
            "completed_at": now_str,
            "observations_processed": observations_processed,
            "patterns_created": patterns_created,
            "patterns_updated": patterns_updated,
            "proposals_created": proposals_created,
            "status": status,
            "error_message": error_message,
        }

        if u_key in self._in_memory_store:
            for r in self._in_memory_store[u_key]:
                if str(r.get("id")) == rid:
                    r.update(update_payload)
                    return r

        try:
            response = (
                self.db.client.table("creator_learning_runs")
                .update(update_payload)
                .eq("user_id", u_key)
                .eq("id", rid)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to complete learning run")
            return rows[0] if rows else None
        except Exception:
            return None

    async def list_by_user(self, user_id: UUID, limit: int = 20) -> list[dict[str, Any]]:
        u_key = str(user_id)
        if u_key in self._in_memory_store:
            items = list(self._in_memory_store[u_key])
            items.sort(key=lambda x: x.get("started_at", ""), reverse=True)
            return items[:limit]

        try:
            response = (
                self.db.client.table("creator_learning_runs")
                .select("*")
                .eq("user_id", u_key)
                .order("started_at", desc=True)
                .limit(limit)
                .execute()
            )
            return self.db.ensure_data(response, "Failed to list learning runs")
        except Exception:
            return []

import uuid
from datetime import datetime, timezone
from uuid import UUID
from typing import Any

from app.repos.supabase_client import SupabaseRepoClient


class IdeaFeedbackRepository:
    _in_memory_store: dict[str, list[dict[str, Any]]] = {}

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    @classmethod
    def clear_memory_store(cls) -> None:
        cls._in_memory_store.clear()

    async def record_feedback(
        self,
        user_id: UUID,
        idea_id: str,
        action: str,
        notes: str | None = None,
    ) -> dict[str, Any]:
        self.db.ensure_user_row(user_id=user_id)
        u_key = str(user_id)
        if u_key not in self._in_memory_store:
            self._in_memory_store[u_key] = []

        now_str = datetime.now(timezone.utc).isoformat()
        rec_id = str(uuid.uuid4())
        record = {
            "id": rec_id,
            "user_id": u_key,
            "idea_id": str(idea_id),
            "action": action.upper(),
            "notes": notes,
            "created_at": now_str,
        }

        self._in_memory_store[u_key].append(record)

        try:
            response = self.db.client.table("idea_feedback").insert(record).execute()
            rows = self.db.ensure_data(response, "Failed to record idea feedback")
            return rows[0]
        except Exception:
            return record

    async def list_by_user(self, user_id: UUID, limit: int = 100) -> list[dict[str, Any]]:
        u_key = str(user_id)
        if u_key in self._in_memory_store:
            items = list(self._in_memory_store[u_key])
            items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            return items[:limit]

        try:
            response = (
                self.db.client.table("idea_feedback")
                .select("*")
                .eq("user_id", u_key)
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )
            return self.db.ensure_data(response, "Failed to fetch idea feedback")
        except Exception:
            return []

    async def get_recent_feedback_signals(self, user_id: UUID, limit: int = 50) -> dict[str, list[dict[str, Any]]]:
        all_feedback = await self.list_by_user(user_id=user_id, limit=limit)
        positive_actions = {"SAVE", "MORE_LIKE_THIS"}
        negative_actions = {"REJECT", "NOT_MY_STYLE", "ALREADY_COVERED", "NOT_RELEVANT", "TOO_DIFFICULT", "LESS_LIKE_THIS"}

        positive = [f for f in all_feedback if f.get("action") in positive_actions]
        negative = [f for f in all_feedback if f.get("action") in negative_actions]

        return {"positive": positive, "negative": negative}

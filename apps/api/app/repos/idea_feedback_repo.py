from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.repos.supabase_client import RepositoryError, SupabaseRepoClient


class IdeaFeedbackRepository:
    """Authoritative repository for ``idea_feedback``."""

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    async def record_feedback(
        self,
        user_id: UUID,
        idea_id: str,
        action: str,
        notes: str | None = None,
    ) -> dict[str, Any]:
        self.db.ensure_user_row(user_id=user_id)
        now_str = datetime.now(timezone.utc).isoformat()
        record = {
            "id": str(uuid.uuid4()),
            "user_id": str(user_id),
            "idea_id": str(idea_id),
            "action": action.upper(),
            "notes": notes,
            "created_at": now_str,
        }
        try:
            response = self.db.client.table("idea_feedback").insert(record).execute()
            rows = self.db.ensure_data(response, "Failed to record idea feedback")
            return rows[0]
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to record idea feedback: {exc}") from exc

    async def list_by_user(self, user_id: UUID, limit: int = 100) -> list[dict[str, Any]]:
        try:
            response = (
                self.db.client.table("idea_feedback")
                .select("*")
                .eq("user_id", str(user_id))
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )
            return self.db.ensure_data(response, "Failed to fetch idea feedback")
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to fetch idea feedback: {exc}") from exc

    async def get_recent_feedback_signals(self, user_id: UUID, limit: int = 50) -> dict[str, list[dict[str, Any]]]:
        all_feedback = await self.list_by_user(user_id=user_id, limit=limit)
        positive_actions = {"SAVE", "MORE_LIKE_THIS"}
        negative_actions = {"REJECT", "NOT_MY_STYLE", "ALREADY_COVERED", "NOT_RELEVANT", "TOO_DIFFICULT", "LESS_LIKE_THIS"}

        positive = [f for f in all_feedback if f.get("action") in positive_actions]
        negative = [f for f in all_feedback if f.get("action") in negative_actions]

        return {"positive": positive, "negative": negative}

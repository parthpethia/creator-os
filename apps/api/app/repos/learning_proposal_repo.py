import uuid
from datetime import datetime, timezone
from uuid import UUID
from typing import Any

from app.repos.supabase_client import SupabaseRepoClient


class LearningProposalRepository:
    _in_memory_store: dict[str, list[dict[str, Any]]] = {}

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    @classmethod
    def clear_memory_store(cls) -> None:
        cls._in_memory_store.clear()

    async def create(self, user_id: UUID, proposal_data: dict[str, Any]) -> dict[str, Any]:
        self.db.ensure_user_row(user_id=user_id)
        u_key = str(user_id)
        if u_key not in self._in_memory_store:
            self._in_memory_store[u_key] = []

        now_str = datetime.now(timezone.utc).isoformat()
        rec_id = str(proposal_data.get("id") or uuid.uuid4())
        record = {
            "id": rec_id,
            "user_id": u_key,
            "pattern_id": str(proposal_data["pattern_id"]) if proposal_data.get("pattern_id") else None,
            "proposal_text": proposal_data["proposal_text"],
            "suggested_action": proposal_data["suggested_action"],
            "status": proposal_data.get("status", "PENDING"),
            "evidence_summary": proposal_data.get("evidence_summary", {}),
            "created_at": proposal_data.get("created_at") or now_str,
            "reviewed_at": None,
        }

        self._in_memory_store[u_key].append(record)

        try:
            response = self.db.client.table("learning_proposals").insert(record).execute()
            rows = self.db.ensure_data(response, "Failed to insert learning proposal")
            return rows[0]
        except Exception:
            return record

    async def list_by_user(self, user_id: UUID, status: str | None = None) -> list[dict[str, Any]]:
        u_key = str(user_id)
        if u_key in self._in_memory_store:
            items = self._in_memory_store[u_key]
            filtered = [it for it in items if status is None or it.get("status") == status]
            filtered.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            return filtered

        try:
            query = (
                self.db.client.table("learning_proposals")
                .select("*")
                .eq("user_id", u_key)
                .order("created_at", desc=True)
            )
            if status:
                query = query.eq("status", status)
            response = query.execute()
            rows = self.db.ensure_data(response, "Failed to fetch learning proposals")
            return rows
        except Exception:
            return []

    async def get_by_id(self, user_id: UUID, proposal_id: UUID | str) -> dict[str, Any] | None:
        u_key = str(user_id)
        pid = str(proposal_id)
        if u_key in self._in_memory_store:
            for item in self._in_memory_store[u_key]:
                if str(item.get("id")) == pid:
                    return item

        try:
            response = (
                self.db.client.table("learning_proposals")
                .select("*")
                .eq("user_id", u_key)
                .eq("id", pid)
                .limit(1)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to get learning proposal")
            return rows[0] if rows else None
        except Exception:
            return None

    async def approve(self, user_id: UUID, proposal_id: UUID | str) -> dict[str, Any] | None:
        u_key = str(user_id)
        pid = str(proposal_id)
        now_str = datetime.now(timezone.utc).isoformat()
        if u_key in self._in_memory_store:
            for item in self._in_memory_store[u_key]:
                if str(item.get("id")) == pid:
                    item["status"] = "APPROVED"
                    item["reviewed_at"] = now_str
                    return item

        try:
            response = (
                self.db.client.table("learning_proposals")
                .update({"status": "APPROVED", "reviewed_at": now_str})
                .eq("user_id", u_key)
                .eq("id", pid)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to approve proposal")
            return rows[0] if rows else None
        except Exception:
            return None

    async def dismiss(self, user_id: UUID, proposal_id: UUID | str) -> dict[str, Any] | None:
        u_key = str(user_id)
        pid = str(proposal_id)
        now_str = datetime.now(timezone.utc).isoformat()
        if u_key in self._in_memory_store:
            for item in self._in_memory_store[u_key]:
                if str(item.get("id")) == pid:
                    item["status"] = "DISMISSED"
                    item["reviewed_at"] = now_str
                    return item

        try:
            response = (
                self.db.client.table("learning_proposals")
                .update({"status": "DISMISSED", "reviewed_at": now_str})
                .eq("user_id", u_key)
                .eq("id", pid)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to dismiss proposal")
            return rows[0] if rows else None
        except Exception:
            return None

    async def has_pending_for_pattern(self, user_id: UUID, pattern_id: UUID | str) -> bool:
        u_key = str(user_id)
        pid = str(pattern_id)
        if u_key in self._in_memory_store:
            for item in self._in_memory_store[u_key]:
                if str(item.get("pattern_id")) == pid and item.get("status") == "PENDING":
                    return True
            return False

        try:
            response = (
                self.db.client.table("learning_proposals")
                .select("id")
                .eq("user_id", u_key)
                .eq("pattern_id", pid)
                .eq("status", "PENDING")
                .limit(1)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to check pending proposals")
            return len(rows) > 0
        except Exception:
            return False

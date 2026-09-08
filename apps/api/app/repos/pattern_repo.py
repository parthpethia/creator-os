import uuid
from datetime import datetime, timezone
from uuid import UUID
from typing import Any

from app.repos.supabase_client import SupabaseRepoClient


class PatternRepository:
    _in_memory_store: dict[str, dict[str, dict[str, Any]]] = {}

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    @classmethod
    def clear_memory_store(cls) -> None:
        cls._in_memory_store.clear()

    async def upsert(self, user_id: UUID, pattern_data: dict[str, Any]) -> dict[str, Any]:
        self.db.ensure_user_row(user_id=user_id)
        u_key = str(user_id)
        if u_key not in self._in_memory_store:
            self._in_memory_store[u_key] = {}

        pattern_key = pattern_data["pattern_key"]
        now_str = datetime.now(timezone.utc).isoformat()
        existing = self._in_memory_store[u_key].get(pattern_key)

        rec_id = str(existing["id"] if existing else pattern_data.get("id") or uuid.uuid4())
        first_obs = existing["first_observed_at"] if existing else pattern_data.get("first_observed_at") or now_str

        record = {
            "id": rec_id,
            "user_id": u_key,
            "pattern_type": pattern_data["pattern_type"],
            "pattern_key": pattern_key,
            "statement": pattern_data["statement"],
            "direction": pattern_data.get("direction", "POSITIVE"),
            "strength": float(pattern_data.get("strength", 1.0)),
            "confidence": float(pattern_data.get("confidence", 0.5)),
            "observation_count": int(pattern_data.get("observation_count", 0)),
            "status": pattern_data.get("status", "EMERGING"),
            "evidence_ids": [str(eid) for eid in pattern_data.get("evidence_ids", [])],
            "source_content_ids": [str(cid) for cid in pattern_data.get("source_content_ids", [])],
            "platform": pattern_data.get("platform", "all"),
            "first_observed_at": first_obs,
            "last_observed_at": pattern_data.get("last_observed_at") or now_str,
            "metadata": pattern_data.get("metadata", {}),
            "created_at": existing["created_at"] if existing else now_str,
            "updated_at": now_str,
        }

        self._in_memory_store[u_key][pattern_key] = record

        try:
            response = (
                self.db.client.table("creator_patterns")
                .upsert(record, on_conflict="user_id,pattern_key")
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to upsert creator pattern")
            return rows[0]
        except Exception:
            return record

    async def bulk_upsert(self, user_id: UUID, pattern_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
        results = []
        for pat in pattern_list:
            res = await self.upsert(user_id=user_id, pattern_data=pat)
            results.append(res)
        return results

    async def list_by_user(
        self,
        user_id: UUID,
        status: str | None = None,
        direction: str | None = None,
    ) -> list[dict[str, Any]]:
        u_key = str(user_id)
        if u_key in self._in_memory_store:
            items = list(self._in_memory_store[u_key].values())
            filtered = [
                it for it in items
                if (status is None or it.get("status") == status)
                and (direction is None or it.get("direction") == direction)
            ]
            filtered.sort(key=lambda x: (x.get("confidence", 0), x.get("strength", 0)), reverse=True)
            return filtered

        try:
            query = (
                self.db.client.table("creator_patterns")
                .select("*")
                .eq("user_id", u_key)
                .order("strength", desc=True)
            )
            if status:
                query = query.eq("status", status)
            if direction:
                query = query.eq("direction", direction)
            response = query.execute()
            rows = self.db.ensure_data(response, "Failed to fetch creator patterns")
            return rows
        except Exception:
            mem_items = list(self._in_memory_store.get(u_key, {}).values())
            if status:
                mem_items = [p for p in mem_items if p.get("status") == status]
            if direction:
                mem_items = [p for p in mem_items if p.get("direction") == direction]
            return sorted(mem_items, key=lambda x: x.get("strength", 0.0), reverse=True)

    async def get_by_key(self, user_id: UUID, pattern_key: str) -> dict[str, Any] | None:
        u_key = str(user_id)
        if u_key in self._in_memory_store and pattern_key in self._in_memory_store[u_key]:
            return self._in_memory_store[u_key][pattern_key]

        try:
            response = (
                self.db.client.table("creator_patterns")
                .select("*")
                .eq("user_id", u_key)
                .eq("pattern_key", pattern_key)
                .limit(1)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to get pattern by key")
            return rows[0] if rows else None
        except Exception:
            return None

    async def get_by_id(self, user_id: UUID, pattern_id: UUID | str) -> dict[str, Any] | None:
        u_key = str(user_id)
        pid = str(pattern_id)
        if u_key in self._in_memory_store:
            for p in self._in_memory_store[u_key].values():
                if str(p.get("id")) == pid:
                    return p

        try:
            response = (
                self.db.client.table("creator_patterns")
                .select("*")
                .eq("user_id", u_key)
                .eq("id", pid)
                .limit(1)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to get pattern by id")
            return rows[0] if rows else None
        except Exception:
            return None

    async def update_status(self, user_id: UUID, pattern_id: UUID | str, new_status: str) -> dict[str, Any] | None:
        u_key = str(user_id)
        pid = str(pattern_id)
        now_str = datetime.now(timezone.utc).isoformat()
        if u_key in self._in_memory_store:
            for p in self._in_memory_store[u_key].values():
                if str(p.get("id")) == pid:
                    p["status"] = new_status
                    p["updated_at"] = now_str
                    return p

        try:
            response = (
                self.db.client.table("creator_patterns")
                .update({"status": new_status, "updated_at": now_str})
                .eq("user_id", u_key)
                .eq("id", pid)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to update pattern status")
            return rows[0] if rows else None
        except Exception:
            return None

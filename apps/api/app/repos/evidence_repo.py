import uuid
from datetime import datetime, timezone
from uuid import UUID
from typing import Any

from app.repos.supabase_client import SupabaseRepoClient


class EvidenceRepository:
    _in_memory_store: dict[str, list[dict[str, Any]]] = {}

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    @classmethod
    def clear_memory_store(cls) -> None:
        cls._in_memory_store.clear()

    async def create(self, user_id: UUID, evidence_data: dict[str, Any]) -> dict[str, Any]:
        self.db.ensure_user_row(user_id=user_id)
        u_key = str(user_id)
        if u_key not in self._in_memory_store:
            self._in_memory_store[u_key] = []

        now_str = datetime.now(timezone.utc).isoformat()
        rec_id = str(evidence_data.get("id") or uuid.uuid4())
        record = {
            "id": rec_id,
            "user_id": u_key,
            "source_type": evidence_data["source_type"],
            "source_id": str(evidence_data["source_id"]),
            "metric": evidence_data["metric"],
            "metric_value": float(evidence_data["metric_value"]),
            "baseline_value": float(evidence_data["baseline_value"]),
            "comparison_value": float(evidence_data.get("comparison_value") or 0.0),
            "relative_delta": float(evidence_data["relative_delta"]),
            "observation_count": int(evidence_data.get("observation_count", 1)),
            "time_window": evidence_data.get("time_window", "all_time"),
            "platform": evidence_data.get("platform", "all"),
            "metadata": evidence_data.get("metadata", {}),
            "created_at": evidence_data.get("created_at") or now_str,
        }

        self._in_memory_store[u_key].append(record)

        try:
            response = self.db.client.table("creator_evidence").insert(record).execute()
            rows = self.db.ensure_data(response, "Failed to insert creator evidence")
            return rows[0]
        except Exception:
            return record

    async def bulk_create(self, user_id: UUID, evidence_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
        u_key = str(user_id)
        if u_key not in self._in_memory_store:
            self._in_memory_store[u_key] = []

        now_str = datetime.now(timezone.utc).isoformat()
        records = []
        for evidence_data in evidence_list:
            rec_id = str(evidence_data.get("id") or uuid.uuid4())
            record = {
                "id": rec_id,
                "user_id": u_key,
                "source_type": evidence_data["source_type"],
                "source_id": str(evidence_data["source_id"]),
                "metric": evidence_data["metric"],
                "metric_value": float(evidence_data["metric_value"]),
                "baseline_value": float(evidence_data["baseline_value"]),
                "comparison_value": float(evidence_data.get("comparison_value") or 0.0),
                "relative_delta": float(evidence_data["relative_delta"]),
                "observation_count": int(evidence_data.get("observation_count", 1)),
                "time_window": evidence_data.get("time_window", "all_time"),
                "platform": evidence_data.get("platform", "all"),
                "metadata": evidence_data.get("metadata", {}),
                "created_at": evidence_data.get("created_at") or now_str,
            }
            records.append(record)

        self._in_memory_store[u_key].extend(records)

        try:
            self.db.ensure_user_row(user_id=user_id)
            response = self.db.client.table("creator_evidence").insert(records).execute()
            rows = self.db.ensure_data(response, "Failed to bulk insert creator evidence")
            return rows
        except Exception:
            return records

    async def list_by_user(
        self,
        user_id: UUID,
        metric: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        u_key = str(user_id)
        memory_items = self._in_memory_store.get(u_key, [])
        if memory_items:
            filtered = [
                item for item in memory_items
                if metric is None or item.get("metric") == metric
            ]
            filtered.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            return filtered[:limit]

        try:
            query = (
                self.db.client.table("creator_evidence")
                .select("*")
                .eq("user_id", u_key)
                .order("created_at", desc=True)
                .limit(limit)
            )
            if metric:
                query = query.eq("metric", metric)
            response = query.execute()
            rows = self.db.ensure_data(response, "Failed to fetch creator evidence")
            return rows
        except Exception:
            return []

    async def get_by_ids(self, user_id: UUID, evidence_ids: list[UUID | str]) -> list[dict[str, Any]]:
        u_key = str(user_id)
        str_ids = {str(eid) for eid in evidence_ids}
        memory_items = self._in_memory_store.get(u_key, [])
        if memory_items:
            return [item for item in memory_items if str(item.get("id")) in str_ids]

        try:
            response = (
                self.db.client.table("creator_evidence")
                .select("*")
                .eq("user_id", u_key)
                .in_("id", list(str_ids))
                .execute()
            )
            return self.db.ensure_data(response, "Failed to fetch evidence by ids")
        except Exception:
            return []

    async def count_by_user(self, user_id: UUID) -> int:
        u_key = str(user_id)
        if u_key in self._in_memory_store:
            return len(self._in_memory_store[u_key])
        try:
            response = (
                self.db.client.table("creator_evidence")
                .select("id", count="exact")
                .eq("user_id", u_key)
                .execute()
            )
            return getattr(response, "count", 0) or len(response.data or [])
        except Exception:
            return 0

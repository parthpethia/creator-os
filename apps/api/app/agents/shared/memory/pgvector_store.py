from uuid import UUID
from datetime import datetime, timezone
from typing import Any

from app.agents.base.memory import MemoryEntry, MemoryQuery
from app.agents.shared.memory.vector_adapter import VectorMemoryAdapter


class PgVectorMemoryStore(VectorMemoryAdapter):
    """Vector memory store using Supabase Postgres + pgvector extension."""

    def __init__(self, supabase_client=None):
        self._client = supabase_client

    def _get_client(self):
        if self._client is None:
            from app.repos.supabase_client import get_supabase_client
            self._client = get_supabase_client()
        return self._client

    async def upsert(self, entry: MemoryEntry, embedding: list[float]) -> None:
        client = self._get_client()
        data = {
            "id": str(entry.id),
            "user_id": entry.agent_id.split(":")[0] if ":" in entry.agent_id else entry.agent_id,
            "agent_id": entry.agent_id,
            "category": entry.category,
            "content": entry.content,
            "embedding": embedding,
            "importance_score": entry.importance_score,
            "access_count": entry.access_count,
            "metadata": {},
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        client.client.table("agent_memory").upsert(data, on_conflict="id").execute()

    async def search(self, query_embedding: list[float], query: MemoryQuery) -> list[MemoryEntry]:
        client = self._get_client()

        params: dict[str, Any] = {
            "query_embedding": query_embedding,
            "match_count": query.limit,
            "match_threshold": 0.5,
        }
        if query.categories:
            params["filter_categories"] = query.categories

        try:
            response = client.client.rpc("match_agent_memory", params).execute()
            return [self._row_to_entry(row) for row in (response.data or [])]
        except Exception:
            return []

    async def delete(self, entry_id: UUID) -> None:
        client = self._get_client()
        client.client.table("agent_memory").delete().eq("id", str(entry_id)).execute()

    async def get_by_category(self, agent_id: str, category: str, limit: int = 20) -> list[MemoryEntry]:
        client = self._get_client()
        response = (
            client.client.table("agent_memory")
            .select("*")
            .eq("agent_id", agent_id)
            .eq("category", category)
            .order("importance_score", desc=True)
            .limit(limit)
            .execute()
        )
        return [self._row_to_entry(row) for row in (response.data or [])]

    def _row_to_entry(self, row: dict[str, Any]) -> MemoryEntry:
        return MemoryEntry(
            id=UUID(row["id"]),
            agent_id=row["agent_id"],
            category=row["category"],
            content=row["content"],
            importance_score=row.get("importance_score", 0.5),
            recency_score=self._calculate_recency(row.get("created_at")),
            access_count=row.get("access_count", 0),
            created_at=self._parse_dt(row.get("created_at")),
            updated_at=self._parse_dt(row.get("updated_at")),
        )

    @staticmethod
    def _parse_dt(value: str | None) -> datetime:
        if value:
            try:
                return datetime.fromisoformat(value)
            except (ValueError, TypeError):
                pass
        return datetime.now(timezone.utc)

    @staticmethod
    def _calculate_recency(created_at_str: str | None) -> float:
        if not created_at_str:
            return 0.5
        try:
            created = datetime.fromisoformat(created_at_str)
            age_hours = (datetime.now(timezone.utc) - created).total_seconds() / 3600
            return max(0.1, 2 ** (-age_hours / 72))
        except (ValueError, TypeError):
            return 0.5

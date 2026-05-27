from uuid import UUID
from typing import Callable, Awaitable

from app.agents.base.memory import MemoryEntry, MemoryQuery, MemoryInterface
from app.agents.shared.memory.redis_memory import RedisSessionMemory
from app.agents.shared.memory.vector_adapter import VectorMemoryAdapter

EmbeddingFn = Callable[[str], Awaitable[list[float]]]


class HybridMemoryManager(MemoryInterface):
    """Unified memory system combining Redis session memory + vector long-term store.

    Retrieval merges results from both stores with importance and recency weighting.
    """

    def __init__(
        self,
        session_store: RedisSessionMemory | None = None,
        vector_store: VectorMemoryAdapter | None = None,
        embedding_fn: EmbeddingFn | None = None,
    ):
        self._session = session_store or RedisSessionMemory()
        self._vector = vector_store
        self._embedding_fn = embedding_fn

    async def store(self, entry: MemoryEntry) -> None:
        await self._session.store(entry)

        if self._vector and self._embedding_fn:
            try:
                embedding = await self._embedding_fn(entry.content)
                await self._vector.upsert(entry, embedding)
            except Exception:
                pass

    async def retrieve(self, query: MemoryQuery) -> list[MemoryEntry]:
        session_results = await self._session.retrieve(query)

        vector_results: list[MemoryEntry] = []
        if self._vector and self._embedding_fn:
            try:
                query_embedding = await self._embedding_fn(query.query)
                vector_results = await self._vector.search(query_embedding, query)
            except Exception:
                pass

        seen_ids: set[UUID] = set()
        merged: list[MemoryEntry] = []

        all_entries = session_results + vector_results
        all_entries.sort(key=lambda e: self._rank_score(e), reverse=True)

        for entry in all_entries:
            if entry.id not in seen_ids:
                seen_ids.add(entry.id)
                merged.append(entry)

        return merged[: query.limit]

    async def summarize(self, entries: list[MemoryEntry]) -> str:
        if not entries:
            return "No relevant memories found."

        categories: dict[str, list[str]] = {}
        for entry in entries:
            categories.setdefault(entry.category, []).append(entry.content)

        parts = []
        for category, contents in categories.items():
            parts.append(f"[{category}]: {' | '.join(contents[:3])}")

        return "\n".join(parts)

    async def forget(self, entry_id: UUID) -> None:
        await self._session.forget(entry_id)
        if self._vector:
            try:
                await self._vector.delete(entry_id)
            except Exception:
                pass

    @staticmethod
    def _rank_score(entry: MemoryEntry) -> float:
        """Composite ranking: importance * 0.4 + recency * 0.4 + access_frequency * 0.2"""
        access_factor = min(entry.access_count / 10, 1.0) if entry.access_count > 0 else 0.0
        return entry.importance_score * 0.4 + entry.recency_score * 0.4 + access_factor * 0.2

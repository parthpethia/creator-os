from abc import ABC, abstractmethod
from uuid import UUID

from app.agents.base.memory import MemoryEntry, MemoryQuery


class VectorMemoryAdapter(ABC):
    """Abstract adapter for vector-based persistent memory stores."""

    @abstractmethod
    async def upsert(self, entry: MemoryEntry, embedding: list[float]) -> None:
        """Store or update a memory entry with its embedding vector."""
        ...

    @abstractmethod
    async def search(self, query_embedding: list[float], query: MemoryQuery) -> list[MemoryEntry]:
        """Search for similar memories using vector similarity."""
        ...

    @abstractmethod
    async def delete(self, entry_id: UUID) -> None:
        """Delete a memory entry."""
        ...

    @abstractmethod
    async def get_by_category(self, agent_id: str, category: str, limit: int = 20) -> list[MemoryEntry]:
        """Retrieve memories by category without vector search."""
        ...

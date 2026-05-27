from abc import ABC, abstractmethod
from datetime import datetime, timezone
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


def _now_utc() -> datetime:
    return datetime.now(tz=timezone.utc)


class MemoryEntry(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    agent_id: str
    category: str
    content: str
    embedding: list[float] | None = None
    importance_score: float = 0.0
    recency_score: float = 1.0
    access_count: int = 0
    created_at: datetime = Field(default_factory=_now_utc)
    updated_at: datetime = Field(default_factory=_now_utc)


class MemoryQuery(BaseModel):
    query: str
    categories: list[str] | None = None
    limit: int = 10
    min_importance: float = 0.0


class MemoryInterface(ABC):
    @abstractmethod
    async def store(self, entry: MemoryEntry) -> None: ...

    @abstractmethod
    async def retrieve(self, query: MemoryQuery) -> list[MemoryEntry]: ...

    @abstractmethod
    async def summarize(self, entries: list[MemoryEntry]) -> str: ...

    @abstractmethod
    async def forget(self, entry_id: UUID) -> None: ...

import pytest
from uuid import uuid4
from datetime import datetime, timezone
from app.agents.base.memory import MemoryEntry, MemoryQuery
from app.agents.shared.memory.redis_memory import RedisSessionMemory


@pytest.fixture
def memory_store():
    return RedisSessionMemory(redis_client=None)  # uses fallback in-memory


@pytest.fixture
def sample_entry():
    return MemoryEntry(
        id=uuid4(),
        agent_id="test_agent",
        category="strategy",
        content="Test memory entry about content strategy",
        importance_score=0.8,
        recency_score=1.0,
        access_count=0,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


class TestRedisSessionMemory:
    @pytest.mark.asyncio
    async def test_store_and_retrieve(self, memory_store, sample_entry):
        await memory_store.store(sample_entry)

        query = MemoryQuery(query="strategy", categories=["strategy"], limit=10)
        results = await memory_store.retrieve(query)

        assert len(results) >= 1
        assert any(r.id == sample_entry.id for r in results)

    @pytest.mark.asyncio
    async def test_category_filtering(self, memory_store):
        entry1 = MemoryEntry(
            id=uuid4(), agent_id="test", category="trends",
            content="Trend insight", importance_score=0.7,
            recency_score=1.0, access_count=0,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        entry2 = MemoryEntry(
            id=uuid4(), agent_id="test", category="strategy",
            content="Strategy insight", importance_score=0.8,
            recency_score=1.0, access_count=0,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        await memory_store.store(entry1)
        await memory_store.store(entry2)

        query = MemoryQuery(query="", categories=["trends"], limit=10)
        results = await memory_store.retrieve(query)

        assert all(r.category == "trends" for r in results)

    @pytest.mark.asyncio
    async def test_importance_filtering(self, memory_store):
        low = MemoryEntry(
            id=uuid4(), agent_id="test", category="general",
            content="Low importance", importance_score=0.2,
            recency_score=1.0, access_count=0,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        high = MemoryEntry(
            id=uuid4(), agent_id="test", category="general",
            content="High importance", importance_score=0.9,
            recency_score=1.0, access_count=0,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        await memory_store.store(low)
        await memory_store.store(high)

        query = MemoryQuery(query="", min_importance=0.5, limit=10)
        results = await memory_store.retrieve(query)

        assert all(r.importance_score >= 0.5 for r in results)

    @pytest.mark.asyncio
    async def test_forget(self, memory_store, sample_entry):
        await memory_store.store(sample_entry)
        await memory_store.forget(sample_entry.id)

        query = MemoryQuery(query="", limit=10)
        results = await memory_store.retrieve(query)

        assert not any(r.id == sample_entry.id for r in results)

    @pytest.mark.asyncio
    async def test_summarize(self, memory_store):
        entries = [
            MemoryEntry(
                id=uuid4(), agent_id="test", category="trends",
                content="AI tools are trending", importance_score=0.8,
                recency_score=1.0, access_count=0,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            ),
            MemoryEntry(
                id=uuid4(), agent_id="test", category="strategy",
                content="Focus on short-form content", importance_score=0.7,
                recency_score=1.0, access_count=0,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            ),
        ]

        summary = await memory_store.summarize(entries)
        assert "trends" in summary.lower() or "strategy" in summary.lower()

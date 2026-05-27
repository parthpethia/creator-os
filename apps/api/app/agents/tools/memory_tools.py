"""Sprint 9: Memory production tools.

These tools wrap the HybridMemoryManager so agents can call memory operations
through the ToolRegistry instead of touching memory internals directly.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from app.agents.base.memory import MemoryEntry, MemoryQuery
from app.agents.base.tools import ToolSpec


def _get_memory_manager():
    """Lazy import to avoid hard dependency at registration."""
    from app.agents.shared.memory.memory_manager import HybridMemoryManager
    from app.agents.shared.memory.redis_memory import RedisSessionMemory

    return HybridMemoryManager(session_store=RedisSessionMemory())


async def _semantic_memory_search(
    params: dict[str, Any], context: dict[str, Any] | None
) -> dict[str, Any]:
    query = params.get("query") or ""
    categories = params.get("categories") or None
    limit = int(params.get("limit", 8))
    min_importance = float(params.get("min_importance", 0.0))

    manager = _get_memory_manager()
    entries = await manager.retrieve(
        MemoryQuery(
            query=query,
            categories=categories,
            limit=limit,
            min_importance=min_importance,
        )
    )

    creator_id = (context or {}).get("creator_id")
    return {
        "query": query,
        "creator_id": creator_id,
        "results": [
            {
                "id": str(e.id),
                "agent_id": e.agent_id,
                "category": e.category,
                "content": e.content,
                "importance": e.importance_score,
                "recency": e.recency_score,
                "access_count": e.access_count,
            }
            for e in entries
        ],
        "count": len(entries),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
    }


async def _save_memory(
    params: dict[str, Any], context: dict[str, Any] | None
) -> dict[str, Any]:
    content = params.get("content") or ""
    category = params.get("category") or "general"
    agent_id = params.get("agent_id") or (context or {}).get("agent_id") or "system"
    importance = float(params.get("importance", 0.6))

    entry = MemoryEntry(
        id=uuid4(),
        agent_id=agent_id,
        category=category,
        content=content,
        importance_score=importance,
        recency_score=1.0,
        access_count=0,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )

    manager = _get_memory_manager()
    try:
        await manager.store(entry)
        stored = True
    except Exception as exc:
        stored = False
        return {"stored": False, "error": str(exc)}

    return {
        "stored": stored,
        "id": str(entry.id),
        "category": category,
        "agent_id": agent_id,
        "importance": importance,
    }


async def _summarize_memory(
    params: dict[str, Any], context: dict[str, Any] | None
) -> dict[str, Any]:
    query = params.get("query") or ""
    categories = params.get("categories") or None
    limit = int(params.get("limit", 10))

    manager = _get_memory_manager()
    entries = await manager.retrieve(
        MemoryQuery(query=query, categories=categories, limit=limit)
    )
    summary = await manager.summarize(entries)
    return {
        "summary": summary,
        "entries_used": len(entries),
        "categories": sorted({e.category for e in entries}),
    }


async def _retrieve_success_patterns(
    params: dict[str, Any], context: dict[str, Any] | None
) -> dict[str, Any]:
    creator_id = params.get("creator_id") or (context or {}).get("creator_id")
    manager = _get_memory_manager()

    query = MemoryQuery(
        query="successful script high retention strong hook",
        categories=["content_patterns", "quality_feedback"],
        limit=10,
        min_importance=0.6,
    )
    entries = await manager.retrieve(query)

    successful: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    for e in entries:
        bucket = successful if e.importance_score >= 0.7 else failures
        bucket.append(
            {
                "id": str(e.id),
                "content": e.content,
                "importance": e.importance_score,
                "category": e.category,
            }
        )

    return {
        "creator_id": str(creator_id) if creator_id else None,
        "successful_patterns": successful,
        "failure_patterns": failures,
        "pattern_count": len(successful) + len(failures),
    }


def register_memory_tools(registry) -> None:
    registry.register(
        ToolSpec(
            name="semantic_memory_search",
            description="Search agent memory using semantic similarity and category filters.",
            schema={"query": "str", "categories": "list", "limit": "int", "min_importance": "float"},
            permissions=["all"],
            timeout_seconds=10,
            max_retries=2,
        ),
        _semantic_memory_search,
    )
    registry.register(
        ToolSpec(
            name="save_memory",
            description="Persist a memory entry with importance score.",
            schema={"content": "str", "category": "str", "importance": "float"},
            permissions=["all"],
            timeout_seconds=10,
            max_retries=2,
        ),
        _save_memory,
    )
    registry.register(
        ToolSpec(
            name="summarize_memory",
            description="Summarize memory entries matching a query and category set.",
            schema={"query": "str", "categories": "list", "limit": "int"},
            permissions=["all"],
            timeout_seconds=10,
            max_retries=1,
        ),
        _summarize_memory,
    )
    registry.register(
        ToolSpec(
            name="retrieve_success_patterns",
            description="Retrieve creator's successful content patterns from memory.",
            schema={"creator_id": "str"},
            permissions=["all"],
            timeout_seconds=10,
            max_retries=2,
        ),
        _retrieve_success_patterns,
    )

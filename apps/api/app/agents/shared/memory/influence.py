"""Sprint 9: Memory Influence Service.

This service is the glue between the HybridMemoryManager and individual agents.
It does three things:
  1. retrieves creator context with semantic ranking + recency decay
  2. amplifies high-importance memories
  3. emits structured retrieval traces consumed by the orchestrator

The output is a `MemoryInfluence` payload that agents inject into prompts and
heuristics, materially changing their outputs.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from app.agents.base.memory import MemoryEntry, MemoryQuery
from app.agents.shared.memory.memory_manager import HybridMemoryManager
from app.agents.shared.memory.redis_memory import RedisSessionMemory

logger = logging.getLogger(__name__)


@dataclass
class MemoryInfluence:
    """Structured memory influence payload attached to agent context."""

    creator_id: UUID | None
    query: str
    entries: list[dict[str, Any]] = field(default_factory=list)
    summary: str = ""
    style_hints: list[str] = field(default_factory=list)
    success_patterns: list[str] = field(default_factory=list)
    failure_patterns: list[str] = field(default_factory=list)
    audience_hints: list[str] = field(default_factory=list)
    influence_score: float = 0.0
    trace_id: str = field(default_factory=lambda: uuid4().hex)
    retrieved_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "creator_id": str(self.creator_id) if self.creator_id else None,
            "query": self.query,
            "entry_count": len(self.entries),
            "entries": self.entries,
            "summary": self.summary,
            "style_hints": self.style_hints,
            "success_patterns": self.success_patterns,
            "failure_patterns": self.failure_patterns,
            "audience_hints": self.audience_hints,
            "influence_score": self.influence_score,
            "trace_id": self.trace_id,
            "retrieved_at": self.retrieved_at.isoformat(),
        }


class MemoryInfluenceService:
    """Retrieves and shapes memory into agent-ready influence payloads."""

    def __init__(self, manager: HybridMemoryManager | None = None) -> None:
        self._manager = manager or HybridMemoryManager(session_store=RedisSessionMemory())

    @property
    def manager(self) -> HybridMemoryManager:
        return self._manager

    async def gather(
        self,
        *,
        creator_id: UUID | None,
        goal: str,
        categories: list[str] | None = None,
        limit: int = 12,
    ) -> MemoryInfluence:
        categories = categories or [
            "creator_style",
            "audience",
            "content_patterns",
            "quality_feedback",
            "trends",
            "strategy",
        ]
        query = MemoryQuery(query=goal, categories=categories, limit=limit)
        try:
            entries = await self._manager.retrieve(query)
        except Exception as exc:
            logger.warning("MemoryInfluenceService.gather retrieve failed: %s", exc)
            entries = []

        ranked = self._rank_entries(entries)
        success, failure, style, audience = self._classify(ranked)
        influence_score = self._compute_influence(ranked)
        summary = await self._safe_summary(ranked)

        return MemoryInfluence(
            creator_id=creator_id,
            query=goal,
            entries=[self._entry_payload(e, score) for e, score in ranked],
            summary=summary,
            style_hints=style,
            success_patterns=success,
            failure_patterns=failure,
            audience_hints=audience,
            influence_score=influence_score,
        )

    async def record_learning(
        self,
        *,
        agent_id: str,
        category: str,
        content: str,
        importance: float = 0.6,
    ) -> str:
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
        try:
            await self._manager.store(entry)
        except Exception as exc:
            logger.warning("MemoryInfluenceService.record_learning store failed: %s", exc)
        return str(entry.id)

    # -------- ranking ----------
    @staticmethod
    def _rank_entries(entries: list[MemoryEntry]) -> list[tuple[MemoryEntry, float]]:
        scored: list[tuple[MemoryEntry, float]] = []
        for entry in entries:
            age_hours = max(0.0, (datetime.now(timezone.utc) - entry.created_at).total_seconds() / 3600.0)
            recency = math.exp(-age_hours / 72.0)
            importance = entry.importance_score
            access = min(entry.access_count / 10.0, 1.0)

            amplified_importance = importance ** 0.6
            score = 0.45 * amplified_importance + 0.35 * recency + 0.2 * access
            scored.append((entry, score))
        scored.sort(key=lambda t: t[1], reverse=True)
        return scored

    @staticmethod
    def _classify(
        ranked: list[tuple[MemoryEntry, float]],
    ) -> tuple[list[str], list[str], list[str], list[str]]:
        successes: list[str] = []
        failures: list[str] = []
        styles: list[str] = []
        audience: list[str] = []
        for entry, _ in ranked:
            text = entry.content
            cat = entry.category.lower()
            if cat == "creator_style":
                styles.append(text)
            elif cat == "audience":
                audience.append(text)
            elif cat == "quality_feedback":
                lowered = text.lower()
                if "approved" in lowered or "score: 0.8" in lowered or "score: 0.9" in lowered:
                    successes.append(text)
                elif "revision_required" in lowered or "rejected" in lowered:
                    failures.append(text)
            elif cat == "content_patterns":
                if entry.importance_score >= 0.7:
                    successes.append(text)
                else:
                    failures.append(text)
        return successes[:5], failures[:5], styles[:5], audience[:5]

    @staticmethod
    def _compute_influence(ranked: list[tuple[MemoryEntry, float]]) -> float:
        if not ranked:
            return 0.0
        scores = [s for _, s in ranked]
        avg = sum(scores) / len(scores)
        coverage = min(1.0, len(ranked) / 10.0)
        return round(0.7 * avg + 0.3 * coverage, 4)

    async def _safe_summary(self, ranked: list[tuple[MemoryEntry, float]]) -> str:
        entries = [e for e, _ in ranked[:8]]
        if not entries:
            return "No memory available."
        try:
            return await self._manager.summarize(entries)
        except Exception:
            return " | ".join(f"[{e.category}] {e.content[:80]}" for e in entries[:4])

    @staticmethod
    def _entry_payload(entry: MemoryEntry, score: float) -> dict[str, Any]:
        return {
            "id": str(entry.id),
            "agent_id": entry.agent_id,
            "category": entry.category,
            "content": entry.content,
            "importance": entry.importance_score,
            "recency": entry.recency_score,
            "access_count": entry.access_count,
            "rank_score": round(score, 4),
        }


_singleton: MemoryInfluenceService | None = None


def get_memory_influence_service() -> MemoryInfluenceService:
    global _singleton
    if _singleton is None:
        _singleton = MemoryInfluenceService()
    return _singleton

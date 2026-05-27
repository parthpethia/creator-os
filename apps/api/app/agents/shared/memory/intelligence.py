"""Memory reinforcement and retrieval intelligence."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4


@dataclass
class MemoryRelationship:
    id: UUID
    source_memory_id: str
    target_memory_id: str
    relationship_type: str
    weight: float = 1.0
    trust: float = 0.5
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "source_memory_id": self.source_memory_id,
            "target_memory_id": self.target_memory_id,
            "relationship_type": self.relationship_type,
            "weight": round(self.weight, 4),
            "trust": round(self.trust, 4),
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
        }


class MemoryIntelligenceService:
    def __init__(self) -> None:
        self._usefulness: dict[str, list[float]] = defaultdict(list)
        self._retrieval_confidence: dict[str, float] = {}
        self._relationships: list[MemoryRelationship] = []
        self._creator_evolution: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self._trust_decay_per_day = 0.002

    def record_retrieval_outcome(self, run: Any, usefulness: float) -> None:
        trace_id = None
        for event in reversed(run.events):
            if event.event_type == "memory_retrieved":
                trace_id = event.data.get("trace_id")
                break
        key = str(trace_id or run.id)
        self._usefulness[key].append(usefulness)
        prev = self._retrieval_confidence.get(key, 0.5)
        self._retrieval_confidence[key] = prev * 0.85 + usefulness * 0.15
        if run.creator_id:
            self._creator_evolution[str(run.creator_id)].append(
                {
                    "workflow_id": str(run.id),
                    "usefulness": usefulness,
                    "recorded_at": datetime.now(timezone.utc).isoformat(),
                }
            )

    def link_memories(
        self,
        source_id: str,
        target_id: str,
        relationship_type: str = "semantic",
        weight: float = 1.0,
    ) -> MemoryRelationship:
        rel = MemoryRelationship(
            id=uuid4(),
            source_memory_id=source_id,
            target_memory_id=target_id,
            relationship_type=relationship_type,
            weight=weight,
        )
        self._relationships.append(rel)
        return rel

    def apply_trust_decay(self, memory_id: str, days_since_access: float) -> float:
        base = self._retrieval_confidence.get(memory_id, 0.5)
        decayed = max(0.05, base - self._trust_decay_per_day * days_since_access)
        self._retrieval_confidence[memory_id] = decayed
        return decayed

    def resolve_contradiction(self, memory_a: str, memory_b: str, winner: str) -> dict[str, Any]:
        self.apply_trust_decay(memory_a if winner != memory_a else memory_b, days_since_access=30)
        rel = self.link_memories(memory_a, memory_b, relationship_type="contradiction_resolved", weight=0.2)
        rel.metadata["winner"] = winner
        return {"resolved": True, "relationship": rel.to_dict()}

    def influence_weight_multiplier(self, trace_id: str | None) -> float:
        if not trace_id:
            return 1.0
        conf = self._retrieval_confidence.get(str(trace_id), 0.5)
        return 0.75 + conf * 0.5

    def snapshot(self) -> dict[str, Any]:
        avg_use = []
        for scores in self._usefulness.values():
            avg_use.append(sum(scores) / len(scores))
        return {
            "retrieval_traces": len(self._usefulness),
            "avg_usefulness": sum(avg_use) / len(avg_use) if avg_use else None,
            "relationship_count": len(self._relationships),
            "relationships": [r.to_dict() for r in self._relationships[-30:]],
            "creator_evolution_samples": {
                k: v[-5:] for k, v in list(self._creator_evolution.items())[:10]
            },
        }


@lru_cache
def get_memory_intelligence() -> MemoryIntelligenceService:
    return MemoryIntelligenceService()

"""Sprint 10: Memory health, pruning, and trust scoring."""
from __future__ import annotations

import hashlib
import math
from collections import defaultdict
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

from app.agents.base.memory import MemoryEntry, MemoryQuery
from app.agents.shared.memory.influence import get_memory_influence_service


class MemoryHealthService:
    async def assess(self, *, sample_query: str = "creator content strategy") -> dict[str, Any]:
        service = get_memory_influence_service()
        influence = await service.gather(creator_id=None, goal=sample_query, limit=25)
        entries_raw = await service.manager.retrieve(
            MemoryQuery(query=sample_query, limit=25)
        )
        entries = entries_raw or []

        duplicates = _find_duplicate_groups(entries)
        contradictions = _find_contradictions(entries)
        clusters = _semantic_clusters(entries)
        trust_scores = [_trust_score(e) for e in entries]

        avg_trust = sum(trust_scores) / len(trust_scores) if trust_scores else 0.0
        return {
            "entry_count": len(entries),
            "influence_score": influence.influence_score,
            "avg_trust": round(avg_trust, 4),
            "duplicate_groups": len(duplicates),
            "contradiction_pairs": len(contradictions),
            "cluster_count": len(clusters),
            "clusters": clusters[:5],
            "retrieval_effectiveness": round(influence.influence_score * avg_trust, 4),
            "recommendations": _recommendations(duplicates, contradictions, avg_trust),
            "assessed_at": datetime.now(timezone.utc).isoformat(),
        }

    async def prune_policy_preview(self, min_trust: float = 0.25) -> dict[str, Any]:
        service = get_memory_influence_service()
        entries = await service.manager.retrieve(MemoryQuery(query="", limit=50))
        to_prune = [e for e in entries if _trust_score(e) < min_trust]
        return {
            "candidates": len(to_prune),
            "min_trust": min_trust,
            "preview": [
                {"id": str(e.id), "category": e.category, "trust": round(_trust_score(e), 3)}
                for e in to_prune[:20]
            ],
        }


def _trust_score(entry: MemoryEntry) -> float:
    age_hours = max(0.0, (datetime.now(timezone.utc) - entry.created_at).total_seconds() / 3600)
    decay = math.exp(-age_hours / (24 * 30))
    access = min(entry.access_count / 20.0, 1.0)
    return 0.5 * entry.importance_score + 0.3 * decay + 0.2 * access


def _content_hash(content: str) -> str:
    return hashlib.sha256(content.strip().lower().encode()).hexdigest()[:16]


def _find_duplicate_groups(entries: list[MemoryEntry]) -> list[list[str]]:
    by_hash: dict[str, list[str]] = defaultdict(list)
    for e in entries:
        by_hash[_content_hash(e.content)].append(str(e.id))
    return [ids for ids in by_hash.values() if len(ids) > 1]


def _find_contradictions(entries: list[MemoryEntry]) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for i, a in enumerate(entries):
        for b in entries[i + 1 :]:
            if a.category != b.category:
                continue
            if ("failed" in a.content.lower() and "approved" in b.content.lower()) or (
                "approved" in a.content.lower() and "failed" in b.content.lower()
            ):
                pairs.append((str(a.id), str(b.id)))
    return pairs


def _semantic_clusters(entries: list[MemoryEntry]) -> list[dict[str, Any]]:
    by_cat: dict[str, list[str]] = defaultdict(list)
    for e in entries:
        by_cat[e.category].append(e.content[:60])
    return [{"category": cat, "size": len(items), "samples": items[:3]} for cat, items in by_cat.items()]


def _recommendations(duplicates: list, contradictions: list, avg_trust: float) -> list[str]:
    recs: list[str] = []
    if duplicates:
        recs.append("Collapse duplicate memory entries to improve retrieval precision")
    if contradictions:
        recs.append("Resolve contradictory quality_feedback memories")
    if avg_trust < 0.4:
        recs.append("Run memory pruning for low-trust episodic entries")
    if not recs:
        recs.append("Memory health is stable; continue reinforcement from successful workflows")
    return recs


@lru_cache
def get_memory_health_service() -> MemoryHealthService:
    return MemoryHealthService()

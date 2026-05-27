from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.agents.base.agent import BaseAgent, AgentInput, ThinkResult, PlanResult
from app.agents.base.memory import MemoryEntry


class MemoryManagerAgent(BaseAgent):
    """Manages long-term memory: stores learnings, retrieves relevant context, and summarizes history."""

    def __init__(self):
        super().__init__(
            agent_id="memory_agent",
            role="memory_agent",
            description="Manages persistent memory for creator preferences, successful patterns, and strategic learnings",
            tools=["vector_search", "memory_store", "memory_retrieve"],
        )
        self._session_memory: dict[str, list[dict]] = {}

    async def think(self, input: AgentInput) -> ThinkResult:
        context = input.context
        upstream = context.get("upstream_results", {})

        thoughts = [
            "Memory operation for workflow",
            f"Upstream results to process: {list(upstream.keys())}",
            f"Creator: {input.creator_id}",
        ]

        has_results_to_store = bool(upstream)

        return ThinkResult(
            thoughts=thoughts,
            next_action="store_and_index" if has_results_to_store else "retrieve_context",
            confidence=0.85,
        )

    async def plan(self, input: AgentInput) -> PlanResult:
        steps = [
            {"action": "extract_learnings", "description": "Extract key insights from workflow results"},
            {"action": "categorize", "description": "Assign memory categories and importance scores"},
            {"action": "store", "description": "Persist to vector store with embeddings"},
            {"action": "summarize", "description": "Update running summaries if needed"},
        ]

        return PlanResult(steps=steps, estimated_complexity="low", dependencies=[])

    async def act(self, input: AgentInput, plan: PlanResult) -> dict[str, Any]:
        context = input.context
        upstream = context.get("upstream_results", {})
        creator_id = str(input.creator_id) if input.creator_id else "system"

        memories_stored: list[dict[str, Any]] = []

        for source_name, source_data in upstream.items():
            if not isinstance(source_data, dict):
                continue

            entries = self._extract_memories(source_name, source_data, creator_id)
            for entry in entries:
                memories_stored.append({
                    "id": str(entry.id),
                    "category": entry.category,
                    "importance": entry.importance_score,
                    "preview": entry.content[:100],
                })

                session_key = f"{creator_id}:{entry.category}"
                if session_key not in self._session_memory:
                    self._session_memory[session_key] = []
                self._session_memory[session_key].append({
                    "content": entry.content,
                    "importance": entry.importance_score,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })

        return {
            "memories_stored": len(memories_stored),
            "entries": memories_stored,
            "categories_updated": list({m["category"] for m in memories_stored}),
            "summary": f"Stored {len(memories_stored)} memory entries across workflow results",
        }

    def _extract_memories(
        self, source: str, data: dict[str, Any], creator_id: str
    ) -> list[MemoryEntry]:
        entries: list[MemoryEntry] = []
        now = datetime.now(timezone.utc)

        if "roadmap" in data:
            entries.append(MemoryEntry(
                id=uuid4(),
                agent_id="strategist",
                category="strategy",
                content=f"Strategy generated: {data.get('summary', 'Strategy execution plan created')}",
                importance_score=0.8,
                recency_score=1.0,
                access_count=0,
                created_at=now,
                updated_at=now,
            ))

        if "trends" in data:
            top_trends = data.get("top_opportunities", data.get("trends", []))[:3]
            for trend in top_trends:
                name = trend.get("name", "Unknown trend")
                entries.append(MemoryEntry(
                    id=uuid4(),
                    agent_id="trend_analyst",
                    category="trends",
                    content=f"Trend identified: {name} (score: {trend.get('composite_score', trend.get('momentum_score', 0)):.2f})",
                    importance_score=0.7,
                    recency_score=1.0,
                    access_count=0,
                    created_at=now,
                    updated_at=now,
                ))

        if "script" in data:
            metadata = data.get("metadata", {})
            entries.append(MemoryEntry(
                id=uuid4(),
                agent_id="scriptwriter",
                category="content_patterns",
                content=f"Script generated for {data.get('format', 'unknown')} format. Hook strength: {metadata.get('hook_strength', 'N/A')}, Retention: {metadata.get('estimated_retention_score', 'N/A')}",
                importance_score=0.75,
                recency_score=1.0,
                access_count=0,
                created_at=now,
                updated_at=now,
            ))

        if "approval_state" in data:
            suggestion_texts = [s.get("message", "") for s in data.get("suggestions", [])[:3]]
            entries.append(MemoryEntry(
                id=uuid4(),
                agent_id="reviewer",
                category="quality_feedback",
                content=f"Review result: {data.get('approval_state')}. Score: {data.get('overall_score', 0):.2f}. Suggestions: {'; '.join(suggestion_texts)}",
                importance_score=0.7,
                recency_score=1.0,
                access_count=0,
                created_at=now,
                updated_at=now,
            ))

        return entries

    async def evaluate(self, result: dict[str, Any]) -> float:
        stored = result.get("memories_stored", 0)
        if stored == 0:
            return 0.5
        return min(0.6 + stored * 0.05, 1.0)

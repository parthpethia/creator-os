"""Outcome-driven strategy evolution with safety checks."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

from app.agents.governance.learning_governance import get_learning_governance
from app.agents.optimization.execution_strategy import StrategyStatus
from app.agents.optimization.outcome_reinforcement import get_outcome_reinforcement
from app.agents.optimization.strategy_engine import get_strategy_engine


@dataclass
class StrategyGeneration:
    id: UUID
    parent_strategy_id: UUID | None
    child_strategy_id: UUID | None
    generation: int
    mutation_type: str
    safety_score: float
    evolutionary_score: float | None
    outcome_grounded: bool
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "parent_strategy_id": str(self.parent_strategy_id) if self.parent_strategy_id else None,
            "child_strategy_id": str(self.child_strategy_id) if self.child_strategy_id else None,
            "generation": self.generation,
            "mutation_type": self.mutation_type,
            "safety_score": round(self.safety_score, 4),
            "evolutionary_score": round(self.evolutionary_score, 4) if self.evolutionary_score is not None else None,
            "outcome_grounded": self.outcome_grounded,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
        }


class StrategyEvolutionEngine:
    def __init__(self) -> None:
        self._generations: list[StrategyGeneration] = []

    def evolve_from_outcomes(self, *, auto_challenger: bool = True) -> dict[str, Any]:
        gov = get_learning_governance()
        engine = get_strategy_engine()
        ranked = engine.rankings_snapshot()
        if not ranked:
            return {"evolved": 0, "reason": "no_strategies"}

        top_id = UUID(ranked[0]["strategy_id"])
        long_term = get_outcome_reinforcement().long_term_strategy_score(top_id)
        safety = gov.mutation_safety_score(long_term.get("avg_net", 0.5), long_term.get("stability", 0.5))
        if safety < 0.45:
            return {"evolved": 0, "reason": "mutation_blocked", "safety_score": safety}

        parent = engine.get(top_id)
        if not parent:
            return {"evolved": 0, "reason": "parent_missing"}

        child = engine.evolve_strategy(top_id)
        if not child:
            return {"evolved": 0, "reason": "evolve_failed"}

        child.lineage = {**child.lineage, "outcome_grounded": True}
        gen = StrategyGeneration(
            id=uuid4(),
            parent_strategy_id=top_id,
            child_strategy_id=child.id,
            generation=parent.version + 1,
            mutation_type="policy_mutate",
            safety_score=safety,
            evolutionary_score=long_term.get("avg_net"),
            outcome_grounded=True,
            metadata={"parent_slug": parent.slug},
        )
        self._generations.append(gen)

        challenger_id = None
        if auto_challenger:
            challenger = engine.generate_challenger(top_id)
            if challenger:
                challenger_id = str(challenger.id)
                self._generations.append(
                    StrategyGeneration(
                        id=uuid4(),
                        parent_strategy_id=top_id,
                        child_strategy_id=challenger.id,
                        generation=parent.version + 1,
                        mutation_type="auto_challenger",
                        safety_score=safety,
                        evolutionary_score=long_term.get("avg_net"),
                        outcome_grounded=True,
                        metadata={"challenger": True},
                    )
                )

        return {
            "evolved": 1,
            "child_strategy_id": str(child.id),
            "challenger_strategy_id": challenger_id,
            "generation": gen.to_dict(),
            "safety_score": safety,
        }

    def list_generations(self, limit: int = 50) -> list[dict[str, Any]]:
        return [g.to_dict() for g in self._generations[-limit:]]

    def quarantine_weak_mutations(self) -> int:
        engine = get_strategy_engine()
        count = 0
        for s in engine.list_strategies(include_archived=False):
            if s.get("status") == StrategyStatus.EXPERIMENTAL.value and s.get("sample_size", 0) >= 6:
                if s.get("effectiveness_score", 0) < 0.3:
                    strat = engine.get(UUID(s["id"]))
                    if strat:
                        strat.status = StrategyStatus.QUARANTINED
                        count += 1
        return count


@lru_cache
def get_strategy_evolution() -> StrategyEvolutionEngine:
    return StrategyEvolutionEngine()

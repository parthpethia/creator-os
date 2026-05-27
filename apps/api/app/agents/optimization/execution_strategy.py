"""Execution strategy definitions for orchestration tuning."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID, uuid4


class StrategyStatus(str, Enum):
    ACTIVE = "active"
    EXPERIMENTAL = "experimental"
    ARCHIVED = "archived"
    QUARANTINED = "quarantined"


@dataclass
class RetryPolicy:
    max_retries: int = 2
    backoff_multiplier: float = 1.5
    escalate_on_failure: bool = True


@dataclass
class BudgetProfile:
    max_cost_usd: float = 1.0
    max_tokens: int = 120_000
    max_revisions: int = 3
    cheap_first: bool = False


@dataclass
class ExecutionStrategy:
    """Tunable bundle applied at workflow submit time."""

    id: UUID = field(default_factory=uuid4)
    name: str = "balanced_default"
    slug: str = "balanced_default"
    status: StrategyStatus = StrategyStatus.ACTIVE
    version: int = 1
    parent_strategy_id: UUID | None = None

    model_policy: str = "balanced"  # balanced | cheap_first | quality_first
    model_overrides: dict[str, str] = field(default_factory=dict)
    review_aggressiveness: float = 0.5  # 0 lenient .. 1 strict
    retry_policy: RetryPolicy = field(default_factory=RetryPolicy)
    memory_weight: float = 1.0
    tool_preferences: dict[str, float] = field(default_factory=dict)
    budget_profile: BudgetProfile = field(default_factory=BudgetProfile)
    planning_weights: dict[str, float] = field(default_factory=dict)

    effectiveness_score: float = 0.5
    sample_size: int = 0
    lineage: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["id"] = str(self.id)
        data["status"] = self.status.value
        if self.parent_strategy_id:
            data["parent_strategy_id"] = str(self.parent_strategy_id)
        else:
            data["parent_strategy_id"] = None
        data["created_at"] = self.created_at.isoformat()
        data["updated_at"] = self.updated_at.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ExecutionStrategy:
        retry = data.get("retry_policy") or {}
        budget = data.get("budget_profile") or {}
        return cls(
            id=UUID(str(data["id"])) if data.get("id") else uuid4(),
            name=data.get("name", "balanced_default"),
            slug=data.get("slug", data.get("name", "balanced_default")),
            status=StrategyStatus(data.get("status", "active")),
            version=int(data.get("version", 1)),
            parent_strategy_id=UUID(str(data["parent_strategy_id"]))
            if data.get("parent_strategy_id")
            else None,
            model_policy=data.get("model_policy", "balanced"),
            model_overrides=dict(data.get("model_overrides") or {}),
            review_aggressiveness=float(data.get("review_aggressiveness", 0.5)),
            retry_policy=RetryPolicy(
                max_retries=int(retry.get("max_retries", 2)),
                backoff_multiplier=float(retry.get("backoff_multiplier", 1.5)),
                escalate_on_failure=bool(retry.get("escalate_on_failure", True)),
            ),
            memory_weight=float(data.get("memory_weight", 1.0)),
            tool_preferences=dict(data.get("tool_preferences") or {}),
            budget_profile=BudgetProfile(
                max_cost_usd=float(budget.get("max_cost_usd", 1.0)),
                max_tokens=int(budget.get("max_tokens", 120_000)),
                max_revisions=int(budget.get("max_revisions", 3)),
                cheap_first=bool(budget.get("cheap_first", False)),
            ),
            planning_weights=dict(data.get("planning_weights") or {}),
            effectiveness_score=float(data.get("effectiveness_score", 0.5)),
            sample_size=int(data.get("sample_size", 0)),
            lineage=dict(data.get("lineage") or {}),
        )

    def apply_review_delta(self, base_approve_min: float) -> float:
        """Map aggressiveness to approve threshold adjustment."""
        delta = (self.review_aggressiveness - 0.5) * 0.12
        return max(0.55, min(0.95, base_approve_min + delta))


def default_strategies() -> list[ExecutionStrategy]:
    return [
        ExecutionStrategy(
            name="Balanced default",
            slug="balanced_default",
            model_policy="balanced",
            review_aggressiveness=0.5,
            effectiveness_score=0.55,
        ),
        ExecutionStrategy(
            name="Cost efficient",
            slug="cost_efficient",
            model_policy="cheap_first",
            review_aggressiveness=0.45,
            budget_profile=BudgetProfile(cheap_first=True, max_revisions=2),
            effectiveness_score=0.5,
        ),
        ExecutionStrategy(
            name="Quality first",
            slug="quality_first",
            model_policy="quality_first",
            review_aggressiveness=0.65,
            budget_profile=BudgetProfile(max_revisions=4, max_cost_usd=2.0),
            memory_weight=1.2,
            effectiveness_score=0.52,
        ),
        ExecutionStrategy(
            name="Fast iteration",
            slug="fast_iteration",
            model_policy="cheap_first",
            review_aggressiveness=0.4,
            retry_policy=RetryPolicy(max_retries=1, escalate_on_failure=False),
            budget_profile=BudgetProfile(max_revisions=1, cheap_first=True),
            planning_weights={"review_depth": 0.5, "parallel_tools": 1.2},
            effectiveness_score=0.48,
        ),
    ]

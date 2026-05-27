"""Adaptive routing weights and model reputation scoring."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4


@dataclass
class RoutingEffectivenessRecord:
    id: UUID
    task_type: str
    provider: str
    model: str
    calls: int = 0
    successes: int = 0
    retries: int = 0
    total_latency_ms: float = 0.0
    total_cost_usd: float = 0.0
    review_successes: int = 0
    review_samples: int = 0
    reputation_score: float = 0.5
    metadata: dict[str, Any] = field(default_factory=dict)
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        avg_latency = self.total_latency_ms / self.calls if self.calls else None
        avg_cost = self.total_cost_usd / self.calls if self.calls else None
        review_rate = self.review_successes / self.review_samples if self.review_samples else None
        return {
            "id": str(self.id),
            "task_type": self.task_type,
            "provider": self.provider,
            "model": self.model,
            "calls": self.calls,
            "successes": self.successes,
            "retries": self.retries,
            "avg_latency_ms": avg_latency,
            "avg_cost_usd": avg_cost,
            "review_success_rate": review_rate,
            "reputation_score": round(self.reputation_score, 4),
            "updated_at": self.updated_at.isoformat(),
        }


class RoutingIntelligenceService:
    def __init__(self) -> None:
        self._records: dict[str, RoutingEffectivenessRecord] = {}

    def _key(self, task_type: str, provider: str, model: str) -> str:
        return f"{task_type}|{provider}|{model}"

    def record_call(
        self,
        *,
        task_type: str,
        provider: str,
        model: str,
        success: bool,
        latency_ms: float = 0.0,
        cost_usd: float = 0.0,
        used_fallback: bool = False,
        review_approved: bool | None = None,
    ) -> RoutingEffectivenessRecord:
        key = self._key(task_type, provider, model)
        rec = self._records.get(key)
        if not rec:
            rec = RoutingEffectivenessRecord(
                id=uuid4(),
                task_type=task_type,
                provider=provider,
                model=model,
            )
            self._records[key] = rec
        rec.calls += 1
        if success:
            rec.successes += 1
        if used_fallback:
            rec.retries += 1
        rec.total_latency_ms += latency_ms
        rec.total_cost_usd += cost_usd
        if review_approved is not None:
            rec.review_samples += 1
            if review_approved:
                rec.review_successes += 1
        rec.reputation_score = self._compute_reputation(rec)
        rec.updated_at = datetime.now(timezone.utc)
        return rec

    def _compute_reputation(self, rec: RoutingEffectivenessRecord) -> float:
        if rec.calls == 0:
            return 0.5
        success_rate = rec.successes / rec.calls
        retry_penalty = min(0.3, rec.retries / max(rec.calls, 1) * 0.2)
        review_boost = 0.0
        if rec.review_samples:
            review_boost = (rec.review_successes / rec.review_samples) * 0.15
        return max(0.0, min(1.0, success_rate * 0.75 + review_boost - retry_penalty + 0.1))

    def routing_weight_bonus(self, task_type: str, provider: str, model: str) -> float:
        rec = self._records.get(self._key(task_type, provider, model))
        if not rec:
            return 0.0
        return (rec.reputation_score - 0.5) * 0.4

    def ingest_from_run(self, run: Any) -> None:
        task_map = {
            "strategist": "strategy",
            "trend_analyst": "trend_analysis",
            "scriptwriter": "script_generation",
            "reviewer": "review",
            "memory_agent": "memory_summary",
        }
        review_ok = None
        if run.last_verdict:
            review_ok = run.last_verdict.decision.value == "APPROVED"
        duration_ms = 0.0
        if run.started_at and run.completed_at:
            duration_ms = (run.completed_at - run.started_at).total_seconds() * 1000
        per_agent = duration_ms / 4 if duration_ms else 0
        succeeded = (run.state.value if hasattr(run.state, "value") else str(run.state)) == "SUCCEEDED"

        for event in run.events:
            if event.event_type != "agent_completed":
                continue
            agent = event.data.get("agent_id")
            task_type = task_map.get(agent, "quick_classify")
            model_info = event.data.get("model") or {}
            provider = model_info.get("provider", "mock")
            model = model_info.get("model", "unknown")
            self.record_call(
                task_type=task_type,
                provider=provider,
                model=model,
                success=succeeded,
                latency_ms=per_agent,
                cost_usd=float(run.budget.cost_used) / 4,
                review_approved=review_ok if agent == "reviewer" else None,
            )

    def effectiveness_report(self, task_type: str | None = None) -> dict[str, Any]:
        records = list(self._records.values())
        if task_type:
            records = [r for r in records if r.task_type == task_type]
        records.sort(key=lambda r: -r.reputation_score)
        return {
            "task_type": task_type,
            "records": [r.to_dict() for r in records],
            "model_comparison": self._comparison_matrix(records),
        }

    def _comparison_matrix(self, records: list[RoutingEffectivenessRecord]) -> list[dict[str, Any]]:
        return [
            {
                "model": f"{r.provider}/{r.model}",
                "task_type": r.task_type,
                "reputation": round(r.reputation_score, 4),
                "calls": r.calls,
            }
            for r in records[:15]
        ]


@lru_cache
def get_routing_intelligence() -> RoutingIntelligenceService:
    return RoutingIntelligenceService()

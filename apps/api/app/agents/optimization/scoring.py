"""Measurable execution scoring for strategy comparison."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass
class ExecutionScoreBreakdown:
    success: float
    quality: float
    cost_efficiency: float
    latency: float
    revision_penalty: float
    memory_usefulness: float
    tool_effectiveness: float
    composite: float

    def to_dict(self) -> dict[str, float]:
        return {
            "success": round(self.success, 4),
            "quality": round(self.quality, 4),
            "cost_efficiency": round(self.cost_efficiency, 4),
            "latency": round(self.latency, 4),
            "revision_penalty": round(self.revision_penalty, 4),
            "memory_usefulness": round(self.memory_usefulness, 4),
            "tool_effectiveness": round(self.tool_effectiveness, 4),
            "composite": round(self.composite, 4),
        }


def score_execution(
    *,
    outcome: str,
    overall_score: float | None,
    revision_count: int,
    cost_usd: float,
    duration_ms: float,
    max_cost_usd: float = 1.0,
    target_duration_ms: float = 120_000,
    memory_influence_score: float | None = None,
    tool_success_rate: float | None = None,
    approval_decision: str | None = None,
) -> ExecutionScoreBreakdown:
    success = 1.0 if outcome == "SUCCEEDED" else 0.0
    if approval_decision == "APPROVED":
        success = max(success, 0.85)
    elif approval_decision == "REJECTED":
        success = min(success, 0.2)

    quality = _clamp(overall_score if overall_score is not None else (0.7 if success else 0.3))

    cost_efficiency = 1.0 - _clamp(cost_usd / max(max_cost_usd, 0.01))
    latency = 1.0 - _clamp(duration_ms / max(target_duration_ms, 1.0))
    revision_penalty = max(0.0, 1.0 - revision_count * 0.15)
    memory_usefulness = _clamp(memory_influence_score if memory_influence_score is not None else 0.5)
    tool_effectiveness = _clamp(tool_success_rate if tool_success_rate is not None else 0.6)

    composite = (
        success * 0.28
        + quality * 0.22
        + cost_efficiency * 0.12
        + latency * 0.08
        + revision_penalty * 0.12
        + memory_usefulness * 0.1
        + tool_effectiveness * 0.08
    )

    return ExecutionScoreBreakdown(
        success=success,
        quality=quality,
        cost_efficiency=cost_efficiency,
        latency=latency,
        revision_penalty=revision_penalty,
        memory_usefulness=memory_usefulness,
        tool_effectiveness=tool_effectiveness,
        composite=_clamp(composite),
    )


def compare_strategy_scores(
    baseline: ExecutionScoreBreakdown,
    challenger: ExecutionScoreBreakdown,
) -> dict[str, Any]:
    delta = challenger.composite - baseline.composite
    winner = "challenger" if delta > 0.02 else ("baseline" if delta < -0.02 else "tie")
    return {
        "winner": winner,
        "delta_composite": round(delta, 4),
        "baseline": baseline.to_dict(),
        "challenger": challenger.to_dict(),
        "compared_at": datetime.now(timezone.utc).isoformat(),
    }


def _clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))

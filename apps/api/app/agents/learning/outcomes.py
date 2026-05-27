"""Sprint 10: Outcome-based learning and reinforcement scoring."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4


@dataclass
class OutcomeRecord:
    id: UUID
    workflow_run_id: UUID
    creator_id: UUID | None
    outcome: str
    approval_decision: str | None
    revision_count: int
    overall_score: float | None
    engagement_score: float | None
    virality_score: float | None
    cost_usd: float
    tokens: int
    metadata: dict[str, Any] = field(default_factory=dict)
    recorded_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class OutcomeLearningService:
    """Tracks outcomes and derives adaptive weights for orchestration."""

    def __init__(self) -> None:
        self._records: list[OutcomeRecord] = []
        self._feedback_log: list[dict[str, Any]] = []
        self._agent_stats: dict[str, dict[str, float]] = defaultdict(
            lambda: {"runs": 0, "success": 0, "total_confidence": 0.0}
        )
        self._tool_stats: dict[str, dict[str, float]] = defaultdict(
            lambda: {"calls": 0, "success": 0}
        )

    def record_from_run(self, run: Any) -> OutcomeRecord:
        final = run.final_output or {}
        review = final.get("review") or {}
        eng = final.get("engagement") or {}
        vir = final.get("virality") or {}

        outcome = run.state.value if hasattr(run.state, "value") else str(run.state)
        approval = None
        if run.last_verdict:
            approval = run.last_verdict.decision.value

        rec = OutcomeRecord(
            id=uuid4(),
            workflow_run_id=run.id,
            creator_id=run.creator_id,
            outcome=outcome,
            approval_decision=approval,
            revision_count=run.revision_count,
            overall_score=_f(review.get("overall_score")),
            engagement_score=_f(eng.get("engagement_score") if isinstance(eng, dict) else None),
            virality_score=_f(vir.get("virality_score") if isinstance(vir, dict) else None),
            cost_usd=float(run.budget.cost_used),
            tokens=int(run.budget.tokens_used),
            metadata={"goal_prefix": (run.goal or "")[:80]},
        )
        self._records.append(rec)
        self._update_reinforcement(rec, run)
        return rec

    def record_feedback(
        self,
        *,
        workflow_run_id: UUID | None,
        creator_id: UUID | None,
        rating: float,
        feedback_type: str = "manual",
        metrics: dict[str, Any] | None = None,
        comment: str | None = None,
    ) -> dict[str, Any]:
        entry = {
            "id": str(uuid4()),
            "workflow_run_id": str(workflow_run_id) if workflow_run_id else None,
            "creator_id": str(creator_id) if creator_id else None,
            "rating": rating,
            "feedback_type": feedback_type,
            "metrics": metrics or {},
            "comment": comment,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
        }
        self._feedback_log.append(entry)
        if workflow_run_id:
            for rec in reversed(self._records):
                if rec.workflow_run_id == workflow_run_id:
                    rec.metadata["creator_rating"] = rating
                    rec.metadata["feedback_metrics"] = metrics or {}
                    break
        return entry

    def ingest_tool_metrics(self, tool_metrics: dict[str, dict[str, float]]) -> None:
        for name, stats in tool_metrics.items():
            self._tool_stats[name]["calls"] += stats.get("calls", 0)
            self._tool_stats[name]["success"] += stats.get("success", 0)

    def adaptive_thresholds(self, base_approve_min: float = 0.8) -> dict[str, float]:
        recent = self._records[-30:]
        if len(recent) < 5:
            return {"approve_min": base_approve_min, "confidence_weight": 1.0}
        approved = sum(1 for r in recent if r.approval_decision == "APPROVED")
        rate = approved / len(recent)
        approve_min = base_approve_min
        if rate < 0.5:
            approve_min = min(0.95, base_approve_min + 0.05)
        elif rate > 0.85:
            approve_min = max(0.65, base_approve_min - 0.03)
        avg_rev = sum(r.revision_count for r in recent) / len(recent)
        confidence_weight = 1.0 + max(0, avg_rev - 1) * 0.05
        return {
            "approve_min": round(approve_min, 3),
            "confidence_weight": round(confidence_weight, 3),
            "approval_rate": round(rate, 3),
        }

    def workflow_effectiveness(self) -> dict[str, Any]:
        if not self._records:
            return {"sample_size": 0}
        success = sum(1 for r in self._records if r.outcome == "SUCCEEDED")
        scores = [r.overall_score for r in self._records if r.overall_score is not None]
        return {
            "sample_size": len(self._records),
            "success_rate": success / len(self._records),
            "avg_score": sum(scores) / len(scores) if scores else None,
            "avg_revisions": sum(r.revision_count for r in self._records) / len(self._records),
            "avg_cost_usd": sum(r.cost_usd for r in self._records) / len(self._records),
        }

    def agent_performance(self) -> dict[str, Any]:
        result = {}
        for agent, stats in self._agent_stats.items():
            runs = stats["runs"] or 1
            result[agent] = {
                "runs": int(stats["runs"]),
                "success_rate": stats["success"] / runs,
                "avg_confidence": stats["total_confidence"] / runs,
            }
        return result

    def tool_effectiveness(self) -> dict[str, Any]:
        result = {}
        for tool, stats in self._tool_stats.items():
            calls = stats["calls"] or 1
            result[tool] = {
                "calls": int(stats["calls"]),
                "success_rate": stats["success"] / calls,
            }
        return result

    def reinforcement_insights(self) -> dict[str, Any]:
        return {
            "adaptive_thresholds": self.adaptive_thresholds(),
            "workflow_effectiveness": self.workflow_effectiveness(),
            "agent_performance": self.agent_performance(),
            "tool_effectiveness": self.tool_effectiveness(),
            "recent_feedback_count": len(self._feedback_log),
        }

    def _update_reinforcement(self, rec: OutcomeRecord, run: Any) -> None:
        for event in run.events:
            if event.event_type != "agent_completed":
                continue
            agent = event.data.get("agent_id") or event.agent_id
            if not agent:
                continue
            self._agent_stats[agent]["runs"] += 1
            if rec.outcome == "SUCCEEDED":
                self._agent_stats[agent]["success"] += 1
            conf = event.data.get("confidence")
            if conf is not None:
                try:
                    self._agent_stats[agent]["total_confidence"] += float(conf)
                except (TypeError, ValueError):
                    pass


def _f(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@lru_cache
def get_outcome_learning() -> OutcomeLearningService:
    return OutcomeLearningService()

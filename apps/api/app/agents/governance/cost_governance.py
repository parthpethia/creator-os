"""Sprint 10: Cost governance and budget forecasting."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID


@dataclass
class CostBreakdown:
    workflow_run_id: UUID
    tokens: int = 0
    tool_cost: float = 0.0
    model_cost: float = 0.0
    retry_cost: float = 0.0
    revision_cost: float = 0.0
    websocket_overhead: float = 0.0
    total_usd: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


class CostGovernanceService:
    TOKEN_USD = 0.000002
    TOOL_USD = 0.0001
    RETRY_USD = 0.0005
    REVISION_USD = 0.002
    WS_EVENT_USD = 0.00001

    def __init__(self) -> None:
        self._by_workflow: dict[UUID, CostBreakdown] = {}
        self._tenant_totals: dict[str, float] = {}

    def record_from_run(self, run: Any) -> CostBreakdown:
        tokens = int(run.budget.tokens_used)
        tool_calls = int(run.budget.tool_calls_used)
        revisions = int(run.revision_count)
        retries = sum(
            1 for e in run.events if e.event_type in ("revision_requested", "agent_failed")
        )
        ws_events = len(run.events)

        model_cost = tokens * self.TOKEN_USD
        tool_cost = tool_calls * self.TOOL_USD
        retry_cost = retries * self.RETRY_USD
        revision_cost = revisions * self.REVISION_USD
        ws_cost = ws_events * self.WS_EVENT_USD
        total = model_cost + tool_cost + retry_cost + revision_cost + ws_cost

        bd = CostBreakdown(
            workflow_run_id=run.id,
            tokens=tokens,
            tool_cost=round(tool_cost, 6),
            model_cost=round(model_cost, 6),
            retry_cost=round(retry_cost, 6),
            revision_cost=round(revision_cost, 6),
            websocket_overhead=round(ws_cost, 6),
            total_usd=round(total, 6),
            metadata={"state": run.state.value if hasattr(run.state, "value") else str(run.state)},
        )
        self._by_workflow[run.id] = bd
        if run.tenant_id:
            key = str(run.tenant_id)
            self._tenant_totals[key] = self._tenant_totals.get(key, 0.0) + total
        run.budget.cost_used = max(run.budget.cost_used, total)
        return bd

    def get_workflow_costs(self, workflow_id: UUID) -> dict[str, Any] | None:
        bd = self._by_workflow.get(workflow_id)
        if not bd:
            return None
        return {
            "workflow_run_id": str(bd.workflow_run_id),
            "tokens": bd.tokens,
            "tool_cost_usd": bd.tool_cost,
            "model_cost_usd": bd.model_cost,
            "retry_cost_usd": bd.retry_cost,
            "revision_cost_usd": bd.revision_cost,
            "websocket_overhead_usd": bd.websocket_overhead,
            "total_usd": bd.total_usd,
            "metadata": bd.metadata,
        }

    def forecast(self, *, expected_tool_calls: int = 20, expected_tokens: int = 50_000) -> dict[str, Any]:
        est = (
            expected_tokens * self.TOKEN_USD
            + expected_tool_calls * self.TOOL_USD
            + 2 * self.REVISION_USD
        )
        return {
            "estimated_usd": round(est, 4),
            "expected_tokens": expected_tokens,
            "expected_tool_calls": expected_tool_calls,
            "cheap_first_savings_pct": 0.15,
        }

    def tenant_quota_status(self, tenant_id: UUID, quota_usd: float = 10.0) -> dict[str, Any]:
        used = self._tenant_totals.get(str(tenant_id), 0.0)
        return {
            "tenant_id": str(tenant_id),
            "quota_usd": quota_usd,
            "used_usd": round(used, 4),
            "remaining_usd": round(max(0, quota_usd - used), 4),
            "pressure": used / quota_usd if quota_usd else 0,
        }

    def anomalies(self, threshold_usd: float = 0.5) -> list[dict[str, Any]]:
        return [
            {
                "workflow_run_id": str(wid),
                "total_usd": bd.total_usd,
                "tokens": bd.tokens,
            }
            for wid, bd in self._by_workflow.items()
            if bd.total_usd >= threshold_usd
        ]


@lru_cache
def get_cost_governance() -> CostGovernanceService:
    return CostGovernanceService()

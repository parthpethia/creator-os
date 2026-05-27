"""Sprint 9: Execution metrics + SLA tracking.

Lightweight in-process metrics that consolidate observability across the
ToolRegistry, ModelRouter, PolicyEngine, and AutonomousCreatorRuntime.
"""
from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Deque
from uuid import UUID


@dataclass
class ExecutionSample:
    workflow_run_id: UUID
    state: str
    started_at: datetime
    completed_at: datetime | None
    duration_ms: float
    revisions: int
    tokens: int
    cost: float


class ExecutionMetrics:
    """Rolling window of workflow execution samples."""

    def __init__(self, capacity: int = 1000) -> None:
        self._samples: Deque[ExecutionSample] = deque(maxlen=capacity)
        self._queue_lag_samples: Deque[float] = deque(maxlen=200)
        self._websocket_fanout_samples: Deque[int] = deque(maxlen=200)
        self._started_at = time.monotonic()

    def record_run(self, sample: ExecutionSample) -> None:
        self._samples.append(sample)

    def record_queue_lag(self, lag_ms: float) -> None:
        self._queue_lag_samples.append(lag_ms)

    def record_websocket_fanout(self, recipients: int) -> None:
        self._websocket_fanout_samples.append(recipients)

    def snapshot(self) -> dict[str, Any]:
        if not self._samples:
            return {
                "workflows_total": 0,
                "uptime_s": time.monotonic() - self._started_at,
            }

        succeeded = sum(1 for s in self._samples if s.state == "SUCCEEDED")
        failed = sum(1 for s in self._samples if s.state in {"FAILED", "ESCALATED"})
        avg_duration_ms = sum(s.duration_ms for s in self._samples) / len(self._samples)
        avg_revisions = sum(s.revisions for s in self._samples) / len(self._samples)
        total_tokens = sum(s.tokens for s in self._samples)
        total_cost = sum(s.cost for s in self._samples)

        return {
            "workflows_total": len(self._samples),
            "succeeded": succeeded,
            "failed": failed,
            "success_rate": succeeded / len(self._samples),
            "avg_duration_ms": avg_duration_ms,
            "avg_revisions": avg_revisions,
            "tokens_total": total_tokens,
            "cost_total_usd": round(total_cost, 4),
            "queue_lag_avg_ms": (
                sum(self._queue_lag_samples) / len(self._queue_lag_samples)
                if self._queue_lag_samples else 0
            ),
            "websocket_avg_fanout": (
                sum(self._websocket_fanout_samples) / len(self._websocket_fanout_samples)
                if self._websocket_fanout_samples else 0
            ),
            "uptime_s": time.monotonic() - self._started_at,
            "captured_at": datetime.now(timezone.utc).isoformat(),
        }


_metrics_singleton: ExecutionMetrics | None = None


def get_execution_metrics() -> ExecutionMetrics:
    global _metrics_singleton
    if _metrics_singleton is None:
        _metrics_singleton = ExecutionMetrics()
    return _metrics_singleton

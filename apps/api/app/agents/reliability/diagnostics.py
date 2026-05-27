"""Sprint 10: Runtime reliability and recovery diagnostics."""
from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID


class ReliabilityDiagnostics:
    STUCK_STATES = {"PLANNING", "ANALYZING", "GENERATING", "REVIEWING", "REVISING", "FINALIZING"}
    STUCK_SECONDS = 900

    def scan(self, runtime) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        stuck: list[dict[str, Any]] = []
        orphans: list[str] = []
        awaiting: list[str] = []

        for run in runtime._runs.values():
            state = run.state.value if hasattr(run.state, "value") else str(run.state)
            if run.paused_for_approval:
                awaiting.append(str(run.id))
            if state in self.STUCK_STATES and run.started_at:
                elapsed = (now - run.started_at).total_seconds()
                if elapsed > self.STUCK_SECONDS:
                    stuck.append(
                        {
                            "workflow_id": str(run.id),
                            "state": state,
                            "elapsed_s": int(elapsed),
                        }
                    )
            if state == "PENDING" and run.started_at is None:
                orphans.append(str(run.id))

        health_score = max(0.0, 1.0 - 0.1 * len(stuck) - 0.05 * len(awaiting))
        return {
            "health_score": round(health_score, 3),
            "stuck_workflows": stuck,
            "orphan_pending": orphans,
            "awaiting_approval": awaiting,
            "scanned_at": now.isoformat(),
        }

    async def recover_stuck(self, runtime, workflow_id: UUID, *, cancel: bool = True) -> bool:
        run = runtime.get_run(workflow_id)
        if not run:
            return False
        if cancel:
            return await runtime.cancel(workflow_id)
        return False


@lru_cache
def get_reliability_diagnostics() -> ReliabilityDiagnostics:
    return ReliabilityDiagnostics()

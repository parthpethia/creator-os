"""Extended reliability with self-healing behaviors."""
from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

from app.agents.reliability.diagnostics import ReliabilityDiagnostics


class SelfHealingReliability(ReliabilityDiagnostics):
    STUCK_SECONDS = 600

    def __init__(self) -> None:
        super().__init__()
        self._recoveries: list[dict[str, Any]] = []

    def reliability_score(self, runtime) -> float:
        scan = self.scan(runtime)
        return float(scan.get("health_score", 0.5))

    def degraded_mode_plan(self, runtime) -> dict[str, Any]:
        scan = self.scan(runtime)
        return {
            "degraded": len(scan.get("stuck_workflows", [])) > 0,
            "fallback_orchestration": "cheap_first",
            "skip_experimental_strategies": True,
            "max_parallel": 3,
        }

    async def recover_autonomous(
        self,
        runtime,
        workflow_id: UUID,
        *,
        cancel: bool = False,
        reroute: bool = True,
    ) -> dict[str, Any]:
        run = runtime.get_run(workflow_id)
        if not run:
            return {"success": False, "reason": "not_found"}

        action = "cancel"
        details: dict[str, Any] = {}
        if cancel:
            ok = await runtime.cancel(workflow_id)
            details["cancelled"] = ok
        elif reroute and run.context.get("execution_strategy_id"):
            from app.agents.optimization.strategy_engine import get_strategy_engine

            fallback = get_strategy_engine().get_by_slug("cost_efficient")
            if fallback:
                run.context["execution_strategy_id"] = str(fallback.id)
                run.context["execution_strategy_slug"] = fallback.slug
                action = "reroute_strategy"
                details["strategy"] = fallback.slug
            ok = True
        else:
            ok = await self.recover_stuck(runtime, workflow_id, cancel=True)
            action = "force_cancel"

        rec = {
            "id": str(uuid4()),
            "workflow_run_id": str(workflow_id),
            "recovery_action": action,
            "reliability_score": self.reliability_score(runtime),
            "details": details,
            "recovered_at": datetime.now(timezone.utc).isoformat(),
        }
        self._recoveries.append(rec)
        return {"success": ok, **rec}

    def list_recoveries(self, limit: int = 50) -> list[dict[str, Any]]:
        return self._recoveries[-limit:]

    def scan_with_healing(self, runtime) -> dict[str, Any]:
        base = self.scan(runtime)
        base["degraded_mode"] = self.degraded_mode_plan(runtime)
        base["recent_recoveries"] = self.list_recoveries(10)
        return base


@lru_cache
def get_self_healing_reliability() -> SelfHealingReliability:
    return SelfHealingReliability()

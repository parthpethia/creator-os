"""Autonomous performance governance and safety controls."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

from app.agents.optimization.execution_strategy import StrategyStatus
from app.agents.optimization.strategy_engine import get_strategy_engine


@dataclass
class GovernanceAlert:
    id: UUID
    alert_type: str
    severity: str
    message: str
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "alert_type": self.alert_type,
            "severity": self.severity,
            "message": self.message,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
        }


class PerformanceGovernanceService:
    def __init__(self) -> None:
        self._kill_switch: bool = False
        self._throttle_rate: float = 1.0
        self._alerts: list[GovernanceAlert] = []
        self._experiment_risk_cap: float = 0.35

    def set_kill_switch(self, enabled: bool, reason: str = "") -> None:
        self._kill_switch = enabled
        if enabled:
            self._raise("kill_switch", "critical", f"Execution kill switch enabled: {reason}")

    def set_throttle(self, rate: float) -> None:
        self._throttle_rate = max(0.0, min(1.0, rate))

    def validate_strategy_for_execution(self, strategy_id: UUID) -> tuple[bool, str]:
        if self._kill_switch:
            return False, "kill_switch_active"
        strategy = get_strategy_engine().get(strategy_id)
        if not strategy:
            return True, "ok"
        if strategy.status == StrategyStatus.QUARANTINED:
            return False, "strategy_quarantined"
        if strategy.effectiveness_score < 0.2 and strategy.sample_size >= 5:
            return False, "strategy_below_safety_floor"
        return True, "ok"

    def score_experiment_risk(self, rollout_percent: float, challenger_score: float) -> float:
        exposure = rollout_percent
        uncertainty = 1.0 - challenger_score
        return min(1.0, exposure * 0.6 + uncertainty * 0.4)

    def check_regression(self, current_success: float, baseline_success: float) -> GovernanceAlert | None:
        if baseline_success <= 0:
            return None
        drop = (baseline_success - current_success) / baseline_success
        if drop > 0.15:
            alert = self._raise(
                "quality_regression",
                "high",
                f"Success rate dropped {drop:.1%} vs baseline",
                {"current": current_success, "baseline": baseline_success},
            )
            self.set_throttle(0.5)
            return alert
        return None

    def detect_runaway(self, *, concurrent_runs: int, max_allowed: int = 50) -> GovernanceAlert | None:
        if concurrent_runs > max_allowed:
            return self._raise(
                "runaway_execution",
                "critical",
                f"Concurrent runs {concurrent_runs} exceed cap {max_allowed}",
                {"concurrent_runs": concurrent_runs},
            )
        return None

    def safety_snapshot(self) -> dict[str, Any]:
        return {
            "kill_switch": self._kill_switch,
            "throttle_rate": self._throttle_rate,
            "alerts": [a.to_dict() for a in self._alerts[-20:]],
        }

    def _raise(self, alert_type: str, severity: str, message: str, metadata: dict | None = None) -> GovernanceAlert:
        alert = GovernanceAlert(
            id=uuid4(),
            alert_type=alert_type,
            severity=severity,
            message=message,
            metadata=metadata or {},
        )
        self._alerts.append(alert)
        return alert


@lru_cache
def get_performance_governance() -> PerformanceGovernanceService:
    return PerformanceGovernanceService()

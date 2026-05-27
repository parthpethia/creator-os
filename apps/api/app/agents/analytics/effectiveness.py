"""Sprint 10: Agent and workflow effectiveness analytics."""
from __future__ import annotations

from functools import lru_cache
from typing import Any

from app.agents.governance.cost_governance import get_cost_governance
from app.agents.learning.outcomes import get_outcome_learning
from app.agents.orchestration.metrics import get_execution_metrics
from app.agents.tools import get_tool_registry


class AgentEffectivenessAnalytics:
    def snapshot(self) -> dict[str, Any]:
        learning = get_outcome_learning()
        learning.ingest_tool_metrics(get_tool_registry().get_metrics())
        runtime = get_execution_metrics().snapshot()
        cost_anomalies = get_cost_governance().anomalies()

        agent_perf = learning.agent_performance()
        scorecards = [
            {
                "agent_id": agent,
                "success_rate": round(stats["success_rate"], 3),
                "avg_confidence": round(stats["avg_confidence"], 3),
                "runs": stats["runs"],
                "grade": _grade(stats["success_rate"]),
            }
            for agent, stats in agent_perf.items()
        ]

        return {
            "runtime": runtime,
            "workflow_effectiveness": learning.workflow_effectiveness(),
            "reinforcement": learning.reinforcement_insights(),
            "agent_scorecards": scorecards,
            "tool_performance": learning.tool_effectiveness(),
            "cost_anomalies": cost_anomalies,
            "bottlenecks": _bottlenecks(runtime, agent_perf),
        }


def _grade(success_rate: float) -> str:
    if success_rate >= 0.85:
        return "A"
    if success_rate >= 0.7:
        return "B"
    if success_rate >= 0.55:
        return "C"
    return "D"


def _bottlenecks(runtime: dict[str, Any], agent_perf: dict[str, Any]) -> list[str]:
    hints: list[str] = []
    if (runtime.get("avg_duration_ms") or 0) > 30_000:
        hints.append("High average workflow duration — check revision loops")
    if (runtime.get("queue_lag_avg_ms") or 0) > 500:
        hints.append("Elevated queue lag — scale Celery workers")
    slow_agents = [a for a, s in agent_perf.items() if s["runs"] >= 3 and s["success_rate"] < 0.5]
    if slow_agents:
        hints.append(f"Low success agents: {', '.join(slow_agents)}")
    return hints


@lru_cache
def get_agent_analytics() -> AgentEffectivenessAnalytics:
    return AgentEffectivenessAnalytics()

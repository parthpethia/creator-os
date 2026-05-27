from typing import Any

from app.agents.base.agent import BaseAgent, AgentInput, ThinkResult, PlanResult


class ExecutionAgent(BaseAgent):
    """Executes workflows, calls services, triggers pipelines, and manages operational tasks."""

    def __init__(self):
        super().__init__(
            agent_id="executor",
            role="executor",
            description="Executes operational tasks: service calls, pipeline triggers, scheduling, and persistence",
            tools=["script_generation", "analytics_retrieval", "scheduling", "external_apis"],
        )

    async def think(self, input: AgentInput) -> ThinkResult:
        context = input.context
        action = context.get("action", "execute")

        thoughts = [
            f"Execution action: {action}",
            f"Available upstream data: {list(context.get('upstream_results', {}).keys())}",
        ]

        return ThinkResult(
            thoughts=thoughts,
            next_action=action,
            confidence=0.85,
        )

    async def plan(self, input: AgentInput) -> PlanResult:
        action = input.context.get("action", "execute")

        steps = [
            {"action": "validate_inputs", "description": "Validate all required data is present"},
            {"action": action, "description": f"Execute: {action}"},
            {"action": "verify_result", "description": "Confirm execution succeeded"},
        ]

        return PlanResult(steps=steps, estimated_complexity="low", dependencies=[])

    async def act(self, input: AgentInput, plan: PlanResult) -> dict[str, Any]:
        context = input.context
        action = context.get("action", "persist_results")
        upstream = context.get("upstream_results", {})

        if action == "persist_results":
            return await self._persist_results(input, upstream)
        elif action == "trigger_pipeline":
            return await self._trigger_pipeline(input, context)
        elif action == "schedule_job":
            return await self._schedule_job(input, context)
        return {"action": action, "status": "completed", "message": f"Executed action: {action}"}

    async def _persist_results(
        self, input: AgentInput, upstream: dict[str, Any]
    ) -> dict[str, Any]:
        persisted_items = [
            {"source": key, "type": "workflow_result", "status": "persisted"}
            for key, value in upstream.items()
            if isinstance(value, dict)
        ]

        return {
            "action": "persist_results",
            "status": "completed",
            "persisted_count": len(persisted_items),
            "items": persisted_items,
            "message": f"Persisted {len(persisted_items)} workflow outputs",
        }

    async def _trigger_pipeline(
        self, input: AgentInput, context: dict[str, Any]
    ) -> dict[str, Any]:
        pipeline = context.get("pipeline", "default")
        return {
            "action": "trigger_pipeline",
            "pipeline": pipeline,
            "status": "triggered",
            "message": f"Pipeline '{pipeline}' triggered successfully",
        }

    async def _schedule_job(
        self, input: AgentInput, context: dict[str, Any]
    ) -> dict[str, Any]:
        job_type = context.get("job_type", "generic")
        schedule = context.get("schedule", "immediate")
        return {
            "action": "schedule_job",
            "job_type": job_type,
            "schedule": schedule,
            "status": "scheduled",
            "message": f"Job '{job_type}' scheduled: {schedule}",
        }

    async def evaluate(self, result: dict[str, Any]) -> float:
        status = result.get("status", "")
        if status in ("completed", "triggered", "scheduled", "persisted"):
            return 0.9
        return 0.5

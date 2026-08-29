import asyncio
import logging
from uuid import UUID
from typing import Any

from app.core.celery_app import celery_app

logger = logging.getLogger(__name__)


def _run_async(coro):
    """Run an async coroutine in a sync Celery task context."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                return pool.submit(asyncio.run, coro).result()
        return loop.run_until_complete(coro)
    except RuntimeError:
        return asyncio.run(coro)


@celery_app.task(bind=True, name="app.agents.tasks.execute_agent_task", max_retries=3, acks_late=True)
def execute_agent_task(self, agent_type: str, task_id: str, input_data: dict[str, Any], workflow_run_id: str | None = None):
    """Execute a single agent task via Celery worker."""
    from app.agents.orchestration.router import AgentRouter
    from app.agents.base.agent import AgentInput
    from app.agents.factory import get_agent_router

    try:
        router = get_agent_router()
        agent = router.resolve(agent_type)

        agent_input = AgentInput(
            goal=input_data.get("goal", ""),
            context=input_data,
            creator_id=UUID(input_data["creator_id"]) if input_data.get("creator_id") else None,
            workflow_run_id=UUID(workflow_run_id) if workflow_run_id else None,
            parent_task_id=UUID(task_id),
        )

        output = _run_async(agent.execute(agent_input))

        return {
            "status": "succeeded",
            "task_id": task_id,
            "agent_type": agent_type,
            "result": output.result,
            "confidence_score": output.confidence_score,
            "duration_ms": output.duration_ms,
            "retries_used": output.retries_used,
        }

    except Exception as exc:
        logger.exception(f"Agent task {task_id} ({agent_type}) failed")
        raise self.retry(exc=exc, countdown=5 * (self.request.retries + 1))


@celery_app.task(bind=True, name="app.agents.tasks.execute_workflow", max_retries=1)
def execute_workflow(self, workflow_id: str, goal: str, context: dict[str, Any], creator_id: str | None = None):
    """Execute a full workflow via Celery (for background processing)."""
    from app.agents.factory import get_orchestrator

    try:
        orchestrator = get_orchestrator()
        run_id = _run_async(
            orchestrator.submit_goal(
                goal=goal,
                context=context,
                creator_id=UUID(creator_id) if creator_id else None,
            )
        )
        return {"workflow_id": str(run_id), "status": "submitted"}

    except Exception as exc:
        logger.exception(f"Workflow execution failed: {workflow_id}")
        raise self.retry(exc=exc, countdown=10)


@celery_app.task(name="app.agents.tasks.memory_compaction")
def memory_compaction():
    """Periodic task to assess memory health and log prune candidates."""
    import asyncio
    logger.info("Running memory compaction task")

    async def _run():
        from app.agents.shared.memory.health import get_memory_health_service

        health = await get_memory_health_service().assess()
        preview = await get_memory_health_service().prune_policy_preview()
        return {"health": health.get("avg_trust"), "prune_candidates": preview.get("candidates", 0)}

    try:
        result = asyncio.run(_run())
    except Exception as exc:
        logger.warning("memory_compaction failed: %s", exc)
        result = {"status": "failed", "error": str(exc)}
    return {"status": "completed", **result}


@celery_app.task(name="app.agents.tasks.process_delayed_outcomes")
def process_delayed_outcomes():
    """Process delayed external metric rewards and ingestion retries."""
    from app.agents.feedback.ingestion import get_feedback_ingestion
    from app.agents.optimization.outcome_reinforcement import get_outcome_reinforcement

    delayed = get_outcome_reinforcement().process_delayed_rewards()
    retries = get_feedback_ingestion().process_pending_retries()
    return {"delayed": delayed, "retries": retries}


@celery_app.task(name="app.agents.tasks.continuous_optimization_cycle")
def continuous_optimization_cycle():
    """Scheduled rebalancing of strategies, routing, and reinforcement."""
    from app.agents.optimization.continuous import get_continuous_optimization

    return get_continuous_optimization().run_cycle(job_name="scheduled")


@celery_app.task(name="app.agents.tasks.evolve_strategies_from_outcomes")
def evolve_strategies_from_outcomes():
    from app.agents.optimization.strategy_evolution import get_strategy_evolution

    evolved = get_strategy_evolution().evolve_from_outcomes()
    quarantined = get_strategy_evolution().quarantine_weak_mutations()
    return {"evolution": evolved, "quarantined": quarantined}


@celery_app.task(name="app.agents.tasks.sync_platform_analytics")
def sync_platform_analytics():
    """Scheduled task to pull platform engagement metrics and update performance snapshots."""
    import asyncio
    from app.services.platform_analytics_service import PlatformMetricsIngestionService

    service = PlatformMetricsIngestionService()
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                result = pool.submit(asyncio.run, service.sync_all_connections()).result()
        else:
            result = loop.run_until_complete(service.sync_all_connections())
    except RuntimeError:
        result = asyncio.run(service.sync_all_connections())

    return result

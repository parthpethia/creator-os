import asyncio
import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from app.agents.base.agent import AgentInput, AgentOutput
from app.agents.base.state import TaskState, WorkflowState
from app.agents.orchestration.planner import WorkflowPlanner
from app.agents.orchestration.router import AgentRouter
from app.agents.orchestration.task_graph import TaskGraph, TaskNode
from app.repos.orchestration_repo import OrchestrationRepository

logger = logging.getLogger(__name__)


class WorkflowRun:
    """Tracks a single workflow execution."""

    def __init__(
        self,
        workflow_id: UUID,
        goal: str,
        creator_id: UUID | None,
        graph: TaskGraph,
    ):
        self.id = workflow_id
        self.goal = goal
        self.creator_id = creator_id
        self.graph = graph
        self.state = WorkflowState.PENDING
        self.started_at: datetime | None = None
        self.completed_at: datetime | None = None
        self.events: list[dict[str, Any]] = []
        self.outputs: dict[UUID, AgentOutput] = {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "goal": self.goal,
            "creator_id": str(self.creator_id) if self.creator_id else None,
            "state": self.state.value if hasattr(self.state, "value") else str(self.state),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "task_count": len(self.graph.nodes),
            "completed_tasks": sum(
                1 for n in self.graph.nodes.values() if n.state == TaskState.SUCCEEDED
            ),
            "failed_tasks": sum(
                1 for n in self.graph.nodes.values() if n.state == TaskState.FAILED
            ),
        }


class OrchestratorEngine:
    """Central orchestration engine that executes workflow task graphs with Supabase persistence and Celery dispatch."""

    def __init__(
        self,
        router: AgentRouter,
        planner: WorkflowPlanner,
        repo: OrchestrationRepository | None = None,
    ):
        self.router = router
        self.planner = planner
        self.repo = repo or OrchestrationRepository()
        self._runs: dict[UUID, WorkflowRun] = {}
        self._event_handlers: list[Any] = []

    def _dispatch_execution(self, run: WorkflowRun, context: dict[str, Any] | None = None) -> None:
        """Dispatch task graph execution via Celery, falling back to asyncio task."""
        from app.core.config import get_settings
        settings = get_settings()

        dispatched = False
        if settings.environment != "test":
            try:
                from app.agents.tasks import execute_workflow
                # Celery task execution attempt
                res = execute_workflow.apply_async(
                    kwargs={
                        "workflow_id": str(run.id),
                        "goal": run.goal,
                        "context": context or {},
                        "creator_id": str(run.creator_id) if run.creator_id else None,
                    }
                )
                if res and hasattr(res, "id"):
                    dispatched = True
            except Exception as exc:
                logger.debug("Celery task dispatch unavailable, executing locally: %s", exc)

        if not dispatched:
            asyncio.create_task(self._execute_workflow(run))

    async def submit_goal(
        self,
        goal: str,
        context: dict[str, Any] | None = None,
        creator_id: UUID | None = None,
    ) -> UUID:
        """Accept a goal, plan it, and start execution."""
        graph = await self.planner.plan_workflow(goal, context or {}, creator_id)
        workflow_id = uuid4()
        graph.workflow_run_id = workflow_id

        run = WorkflowRun(
            workflow_id=workflow_id, goal=goal, creator_id=creator_id, graph=graph
        )
        self._runs[workflow_id] = run

        await self.repo.upsert_workflow_run(
            workflow_id=workflow_id,
            goal=goal,
            creator_id=creator_id,
            state=run.state.value,
            context=context or {},
            task_graph={"nodes": [n.name for n in graph.nodes.values()]},
        )
        await self.repo.save_agent_tasks(
            workflow_id=workflow_id,
            tasks=[
                {
                    "id": n.id,
                    "name": n.name,
                    "agent_type": n.agent_type,
                    "state": n.state.value,
                    "input_data": n.input_data,
                    "dependencies": n.dependencies,
                }
                for n in graph.nodes.values()
            ],
            creator_id=creator_id,
        )

        self._emit_event(
            workflow_id, "workflow_created", {"goal": goal, "task_count": len(graph.nodes)}
        )

        self._dispatch_execution(run, context)
        return workflow_id

    async def submit_workflow(
        self,
        graph: TaskGraph,
        goal: str,
        creator_id: UUID | None = None,
    ) -> UUID:
        """Submit a pre-built task graph for execution."""
        workflow_id = uuid4()
        graph.workflow_run_id = workflow_id

        run = WorkflowRun(
            workflow_id=workflow_id, goal=goal, creator_id=creator_id, graph=graph
        )
        self._runs[workflow_id] = run

        await self.repo.upsert_workflow_run(
            workflow_id=workflow_id,
            goal=goal,
            creator_id=creator_id,
            state=run.state.value,
            task_graph={"nodes": [n.name for n in graph.nodes.values()]},
        )
        await self.repo.save_agent_tasks(
            workflow_id=workflow_id,
            tasks=[
                {
                    "id": n.id,
                    "name": n.name,
                    "agent_type": n.agent_type,
                    "state": n.state.value,
                    "input_data": n.input_data,
                    "dependencies": n.dependencies,
                }
                for n in graph.nodes.values()
            ],
            creator_id=creator_id,
        )

        self._emit_event(
            workflow_id, "workflow_created", {"goal": goal, "task_count": len(graph.nodes)}
        )

        self._dispatch_execution(run)
        return workflow_id

    async def get_status(self, workflow_id: UUID) -> dict[str, Any] | None:
        run = self._runs.get(workflow_id)
        if run:
            return run.to_dict()

        db_run = await self.repo.get_workflow_run(workflow_id)
        if db_run:
            tasks = await self.repo.get_agent_tasks(workflow_id)
            return {
                "id": db_run["id"],
                "goal": db_run["goal"],
                "creator_id": db_run.get("user_id"),
                "state": db_run["state"].upper(),
                "started_at": db_run.get("started_at"),
                "completed_at": db_run.get("completed_at"),
                "task_count": len(tasks),
                "completed_tasks": sum(1 for t in tasks if t.get("state") == "succeeded"),
                "failed_tasks": sum(1 for t in tasks if t.get("state") == "failed"),
            }
        return None

    async def get_workflow_detail(self, workflow_id: UUID) -> dict[str, Any] | None:
        run = self._runs.get(workflow_id)
        if run:
            return {
                **run.to_dict(),
                "tasks": {
                    str(tid): {
                        "name": node.name,
                        "agent_type": node.agent_type,
                        "state": node.state.value if hasattr(node.state, "value") else str(node.state),
                        "retries": node.retries,
                        "result": node.result,
                    }
                    for tid, node in run.graph.nodes.items()
                },
                "events": run.events[-50:],
            }

        db_run = await self.repo.get_workflow_run(workflow_id)
        if db_run:
            tasks = await self.repo.get_agent_tasks(workflow_id)
            traces = await self.repo.get_execution_traces(workflow_id)
            return {
                "id": db_run["id"],
                "goal": db_run["goal"],
                "creator_id": db_run.get("user_id"),
                "state": db_run["state"].upper(),
                "started_at": db_run.get("started_at"),
                "completed_at": db_run.get("completed_at"),
                "task_count": len(tasks),
                "completed_tasks": sum(1 for t in tasks if t.get("state") == "succeeded"),
                "failed_tasks": sum(1 for t in tasks if t.get("state") == "failed"),
                "tasks": {
                    t["id"]: {
                        "name": t.get("name"),
                        "agent_type": t.get("agent_type"),
                        "state": (t.get("state") or "").upper(),
                        "retries": t.get("retries", 0),
                        "result": t.get("result"),
                    }
                    for t in tasks
                },
                "events": [
                    {
                        "workflow_id": str(workflow_id),
                        "event_type": tr.get("event_type"),
                        "data": tr.get("data", {}),
                        "timestamp": tr.get("timestamp"),
                    }
                    for tr in traces
                ],
            }
        return None

    async def retry_workflow(self, workflow_id: UUID) -> bool:
        run = self._runs.get(workflow_id)
        if not run or run.state not in (WorkflowState.FAILED, WorkflowState.PAUSED):
            return False

        for node in run.graph.nodes.values():
            if node.state in (TaskState.FAILED, TaskState.RETRYING):
                node.state = TaskState.PENDING
                node.retries = 0

        run.state = WorkflowState.RUNNING
        await self.repo.upsert_workflow_run(
            workflow_id=workflow_id,
            goal=run.goal,
            creator_id=run.creator_id,
            state=run.state.value,
        )
        self._emit_event(workflow_id, "workflow_retried", {})
        self._dispatch_execution(run)
        return True

    async def cancel_workflow(self, workflow_id: UUID) -> bool:
        run = self._runs.get(workflow_id)
        if not run or run.state in (WorkflowState.SUCCEEDED, WorkflowState.CANCELLED):
            return False

        run.state = WorkflowState.CANCELLED
        for node in run.graph.nodes.values():
            if node.state in (TaskState.PENDING, TaskState.RUNNING):
                node.state = TaskState.CANCELLED

        run.completed_at = datetime.now(timezone.utc)
        await self.repo.upsert_workflow_run(
            workflow_id=workflow_id,
            goal=run.goal,
            creator_id=run.creator_id,
            state=run.state.value,
            completed_at=run.completed_at,
        )
        self._emit_event(workflow_id, "workflow_cancelled", {})
        return True

    async def _execute_workflow(self, run: WorkflowRun) -> None:
        """Execute the task graph respecting dependencies."""
        run.state = WorkflowState.RUNNING
        run.started_at = datetime.now(timezone.utc)
        await self.repo.upsert_workflow_run(
            workflow_id=run.id,
            goal=run.goal,
            creator_id=run.creator_id,
            state=run.state.value,
            started_at=run.started_at,
        )
        self._emit_event(run.id, "workflow_started", {})

        try:
            while not run.graph.is_complete():
                if run.state == WorkflowState.CANCELLED:
                    break

                ready_tasks = run.graph.get_ready_tasks()
                if not ready_tasks:
                    pending = [
                        n
                        for n in run.graph.nodes.values()
                        if n.state in (TaskState.PENDING, TaskState.RETRYING)
                    ]
                    if pending:
                        run.state = WorkflowState.FAILED
                        break
                    await asyncio.sleep(0.1)
                    continue

                tasks = [self._execute_task(run, node) for node in ready_tasks]
                await asyncio.gather(*tasks, return_exceptions=True)

            if run.state != WorkflowState.CANCELLED:
                run.state = (
                    WorkflowState.SUCCEEDED
                    if not run.graph.has_failures()
                    else WorkflowState.FAILED
                )

            run.completed_at = datetime.now(timezone.utc)
            await self.repo.upsert_workflow_run(
                workflow_id=run.id,
                goal=run.goal,
                creator_id=run.creator_id,
                state=run.state.value,
                completed_at=run.completed_at,
                outputs={str(k): (v.result if hasattr(v, "result") else str(v)) for k, v in run.outputs.items()},
            )
            self._emit_event(run.id, "workflow_completed", {"state": run.state.value})

        except Exception as e:
            logger.exception(f"Workflow {run.id} failed with unexpected error")
            run.state = WorkflowState.FAILED
            run.completed_at = datetime.now(timezone.utc)
            await self.repo.upsert_workflow_run(
                workflow_id=run.id,
                goal=run.goal,
                creator_id=run.creator_id,
                state=run.state.value,
                error_message=str(e),
                completed_at=run.completed_at,
            )
            self._emit_event(run.id, "workflow_error", {"error": str(e)})

    async def _execute_task(self, run: WorkflowRun, node: TaskNode) -> None:
        """Execute a single task node using the appropriate agent."""
        run.graph.mark_running(node.id)
        self._emit_event(
            run.id,
            "task_started",
            {"task_id": str(node.id), "agent_type": node.agent_type, "name": node.name},
        )

        try:
            agent = self.router.resolve(node.agent_type)

            dep_results: dict[str, dict[str, Any]] = {}
            for dep_id in node.dependencies:
                dep_node = run.graph.nodes.get(dep_id)
                if dep_node and dep_node.result:
                    dep_results[dep_node.name] = dep_node.result

            agent_input = AgentInput(
                goal=node.input_data.get("goal", node.name),
                context={**node.input_data, "upstream_results": dep_results},
                creator_id=run.creator_id,
                workflow_run_id=run.id,
                parent_task_id=node.id,
                max_retries=node.max_retries,
                timeout_seconds=node.timeout_seconds,
            )

            output = await asyncio.wait_for(
                agent.execute(agent_input),
                timeout=node.timeout_seconds,
            )

            run.outputs[node.id] = output
            run.graph.mark_succeeded(node.id, output.result)
            await self.repo.save_agent_tasks(
                run.id,
                [
                    {
                        "id": node.id,
                        "name": node.name,
                        "agent_type": node.agent_type,
                        "state": node.state.value,
                        "result": output.result,
                    }
                ],
                creator_id=run.creator_id,
            )
            self._emit_event(
                run.id,
                "task_succeeded",
                {
                    "task_id": str(node.id),
                    "confidence": output.confidence_score,
                    "duration_ms": output.duration_ms,
                },
            )

        except asyncio.TimeoutError:
            run.graph.mark_failed(node.id)
            await self.repo.save_agent_tasks(
                run.id,
                [
                    {
                        "id": node.id,
                        "name": node.name,
                        "agent_type": node.agent_type,
                        "state": node.state.value,
                        "error_message": "Timeout",
                    }
                ],
                creator_id=run.creator_id,
            )
            self._emit_event(run.id, "task_timeout", {"task_id": str(node.id)})

        except Exception as e:
            logger.exception(f"Task {node.id} ({node.name}) failed")
            run.graph.mark_failed(node.id)
            from app.services.alert_manager_service import alert_manager
            alert_manager.dispatch_alert(
                category="workflow",
                severity="WARNING",
                title=f"Workflow Task Failed: {node.name}",
                details={"task_id": str(node.id), "agent_type": node.agent_type, "error": str(e)},
                creator_id=run.creator_id,
            )
            await self.repo.save_agent_tasks(
                run.id,
                [
                    {
                        "id": node.id,
                        "name": node.name,
                        "agent_type": node.agent_type,
                        "state": node.state.value,
                        "error_message": str(e),
                    }
                ],
                creator_id=run.creator_id,
            )
            self._emit_event(
                run.id, "task_failed", {"task_id": str(node.id), "error": str(e)}
            )

    def _emit_event(self, workflow_id: UUID, event_type: str, data: dict[str, Any]) -> None:
        event = {
            "workflow_id": str(workflow_id),
            "event_type": event_type,
            "data": data,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        run = self._runs.get(workflow_id)
        creator_id = run.creator_id if run else None
        if run:
            run.events.append(event)
        for handler in self._event_handlers:
            try:
                handler(event)
            except Exception:
                pass

        try:
            asyncio.create_task(
                self.repo.save_execution_trace(
                    workflow_id=workflow_id,
                    event_type=event_type,
                    data=data,
                    creator_id=creator_id,
                )
            )
        except Exception:
            pass

    def on_event(self, handler: Any) -> None:
        """Register an event handler for workflow events."""
        self._event_handlers.append(handler)

    def get_all_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return recent workflow runs."""
        runs = sorted(
            self._runs.values(),
            key=lambda r: r.started_at or datetime.min.replace(tzinfo=timezone.utc),
            reverse=True,
        )
        return [r.to_dict() for r in runs[:limit]]

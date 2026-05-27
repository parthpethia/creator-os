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
            "state": self.state.value,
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
    """Central orchestration engine that executes workflow task graphs."""

    def __init__(self, router: AgentRouter, planner: WorkflowPlanner):
        self.router = router
        self.planner = planner
        self._runs: dict[UUID, WorkflowRun] = {}
        self._event_handlers: list[Any] = []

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

        self._emit_event(
            workflow_id, "workflow_created", {"goal": goal, "task_count": len(graph.nodes)}
        )

        asyncio.create_task(self._execute_workflow(run))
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

        self._emit_event(
            workflow_id, "workflow_created", {"goal": goal, "task_count": len(graph.nodes)}
        )

        asyncio.create_task(self._execute_workflow(run))
        return workflow_id

    async def get_status(self, workflow_id: UUID) -> dict[str, Any] | None:
        run = self._runs.get(workflow_id)
        if not run:
            return None
        return run.to_dict()

    async def get_workflow_detail(self, workflow_id: UUID) -> dict[str, Any] | None:
        run = self._runs.get(workflow_id)
        if not run:
            return None
        return {
            **run.to_dict(),
            "tasks": {
                str(tid): {
                    "name": node.name,
                    "agent_type": node.agent_type,
                    "state": node.state.value,
                    "retries": node.retries,
                    "result": node.result,
                }
                for tid, node in run.graph.nodes.items()
            },
            "events": run.events[-50:],
        }

    async def retry_workflow(self, workflow_id: UUID) -> bool:
        run = self._runs.get(workflow_id)
        if not run or run.state not in (WorkflowState.FAILED, WorkflowState.PAUSED):
            return False

        for node in run.graph.nodes.values():
            if node.state in (TaskState.FAILED, TaskState.RETRYING):
                node.state = TaskState.PENDING
                node.retries = 0

        run.state = WorkflowState.RUNNING
        self._emit_event(workflow_id, "workflow_retried", {})
        asyncio.create_task(self._execute_workflow(run))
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
        self._emit_event(workflow_id, "workflow_cancelled", {})
        return True

    async def _execute_workflow(self, run: WorkflowRun) -> None:
        """Execute the task graph respecting dependencies."""
        run.state = WorkflowState.RUNNING
        run.started_at = datetime.now(timezone.utc)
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
            self._emit_event(run.id, "workflow_completed", {"state": run.state.value})

        except Exception as e:
            logger.exception(f"Workflow {run.id} failed with unexpected error")
            run.state = WorkflowState.FAILED
            run.completed_at = datetime.now(timezone.utc)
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
            self._emit_event(run.id, "task_timeout", {"task_id": str(node.id)})

        except Exception as e:
            logger.exception(f"Task {node.id} ({node.name}) failed")
            run.graph.mark_failed(node.id)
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
        if run:
            run.events.append(event)
        for handler in self._event_handlers:
            try:
                handler(event)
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

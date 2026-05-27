from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from app.agents.base.state import TaskState


class TaskNode(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    name: str
    agent_type: str
    input_data: dict[str, Any] = {}
    dependencies: list[UUID] = []
    state: TaskState = TaskState.PENDING
    result: dict[str, Any] | None = None
    retries: int = 0
    max_retries: int = 3
    timeout_seconds: int = 300
    priority: int = 0


class TaskGraph(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    workflow_run_id: UUID | None = None
    nodes: dict[UUID, TaskNode] = {}

    def add_task(
        self,
        name: str,
        agent_type: str,
        input_data: dict[str, Any] | None = None,
        dependencies: list[UUID] | None = None,
        priority: int = 0,
        timeout_seconds: int = 300,
    ) -> UUID:
        node = TaskNode(
            name=name,
            agent_type=agent_type,
            input_data=input_data or {},
            dependencies=dependencies or [],
            priority=priority,
            timeout_seconds=timeout_seconds,
        )
        self.nodes[node.id] = node
        return node.id

    def get_ready_tasks(self) -> list[TaskNode]:
        """Return tasks whose dependencies are all SUCCEEDED and that are still PENDING."""
        ready: list[TaskNode] = []
        for node in self.nodes.values():
            if node.state != TaskState.PENDING:
                continue
            deps_met = all(
                self.nodes[dep_id].state == TaskState.SUCCEEDED
                for dep_id in node.dependencies
                if dep_id in self.nodes
            )
            if deps_met:
                ready.append(node)
        return sorted(ready, key=lambda n: -n.priority)

    def mark_running(self, task_id: UUID) -> None:
        self.nodes[task_id].state = TaskState.RUNNING

    def mark_succeeded(self, task_id: UUID, result: dict[str, Any]) -> None:
        self.nodes[task_id].state = TaskState.SUCCEEDED
        self.nodes[task_id].result = result

    def mark_failed(self, task_id: UUID) -> None:
        node = self.nodes[task_id]
        if node.retries < node.max_retries:
            node.state = TaskState.RETRYING
            node.retries += 1
        else:
            node.state = TaskState.FAILED

    def is_complete(self) -> bool:
        return all(
            n.state in (TaskState.SUCCEEDED, TaskState.FAILED, TaskState.CANCELLED)
            for n in self.nodes.values()
        )

    def has_failures(self) -> bool:
        return any(n.state == TaskState.FAILED for n in self.nodes.values())

    def get_results(self) -> dict[UUID, dict[str, Any]]:
        return {nid: n.result for nid, n in self.nodes.items() if n.result is not None}

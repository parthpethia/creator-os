import pytest
from uuid import uuid4
from app.agents.orchestration.task_graph import TaskGraph, TaskNode
from app.agents.base.state import TaskState


class TestTaskGraph:
    def test_add_task_returns_uuid(self):
        graph = TaskGraph()
        task_id = graph.add_task(name="test", agent_type="strategist")
        assert task_id in graph.nodes
        assert graph.nodes[task_id].name == "test"
        assert graph.nodes[task_id].agent_type == "strategist"

    def test_get_ready_tasks_no_dependencies(self):
        graph = TaskGraph()
        graph.add_task(name="a", agent_type="strategist")
        graph.add_task(name="b", agent_type="trend_analyst")

        ready = graph.get_ready_tasks()
        assert len(ready) == 2

    def test_get_ready_tasks_with_dependencies(self):
        graph = TaskGraph()
        id_a = graph.add_task(name="a", agent_type="strategist")
        graph.add_task(name="b", agent_type="scriptwriter", dependencies=[id_a])

        ready = graph.get_ready_tasks()
        assert len(ready) == 1
        assert ready[0].name == "a"

    def test_ready_tasks_after_dependency_completes(self):
        graph = TaskGraph()
        id_a = graph.add_task(name="a", agent_type="strategist")
        graph.add_task(name="b", agent_type="scriptwriter", dependencies=[id_a])

        graph.mark_running(id_a)
        graph.mark_succeeded(id_a, {"result": "done"})

        ready = graph.get_ready_tasks()
        assert len(ready) == 1
        assert ready[0].name == "b"

    def test_mark_failed_with_retries(self):
        graph = TaskGraph()
        id_a = graph.add_task(name="a", agent_type="strategist")
        graph.nodes[id_a].max_retries = 2

        graph.mark_running(id_a)
        graph.mark_failed(id_a)

        assert graph.nodes[id_a].state == TaskState.RETRYING
        assert graph.nodes[id_a].retries == 1

    def test_mark_failed_exceeds_retries(self):
        graph = TaskGraph()
        id_a = graph.add_task(name="a", agent_type="strategist")
        graph.nodes[id_a].max_retries = 1

        graph.mark_running(id_a)
        graph.mark_failed(id_a)  # retry 1
        assert graph.nodes[id_a].state == TaskState.RETRYING

        graph.nodes[id_a].state = TaskState.RUNNING
        graph.mark_failed(id_a)  # exceeds max
        assert graph.nodes[id_a].state == TaskState.FAILED

    def test_is_complete(self):
        graph = TaskGraph()
        id_a = graph.add_task(name="a", agent_type="strategist")
        id_b = graph.add_task(name="b", agent_type="reviewer")

        assert not graph.is_complete()

        graph.mark_running(id_a)
        graph.mark_succeeded(id_a, {})
        assert not graph.is_complete()

        graph.mark_running(id_b)
        graph.mark_succeeded(id_b, {})
        assert graph.is_complete()

    def test_has_failures(self):
        graph = TaskGraph()
        id_a = graph.add_task(name="a", agent_type="strategist")
        graph.nodes[id_a].max_retries = 0

        graph.mark_running(id_a)
        graph.mark_failed(id_a)

        assert graph.has_failures()

    def test_priority_ordering(self):
        graph = TaskGraph()
        graph.add_task(name="low", agent_type="memory_agent", priority=1)
        graph.add_task(name="high", agent_type="strategist", priority=10)
        graph.add_task(name="mid", agent_type="reviewer", priority=5)

        ready = graph.get_ready_tasks()
        assert ready[0].name == "high"
        assert ready[1].name == "mid"
        assert ready[2].name == "low"

    def test_get_results(self):
        graph = TaskGraph()
        id_a = graph.add_task(name="a", agent_type="strategist")
        id_b = graph.add_task(name="b", agent_type="reviewer")

        graph.mark_running(id_a)
        graph.mark_succeeded(id_a, {"key": "value"})

        results = graph.get_results()
        assert id_a in results
        assert results[id_a] == {"key": "value"}
        assert id_b not in results


class TestTaskNode:
    def test_defaults(self):
        node = TaskNode(name="test", agent_type="strategist")
        assert node.state == TaskState.PENDING
        assert node.retries == 0
        assert node.max_retries == 3
        assert node.timeout_seconds == 300

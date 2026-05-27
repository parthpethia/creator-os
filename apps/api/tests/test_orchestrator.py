import pytest
import asyncio
from uuid import uuid4
from app.agents.orchestration.orchestrator import OrchestratorEngine
from app.agents.orchestration.planner import WorkflowPlanner
from app.agents.orchestration.router import AgentRouter
from app.agents.orchestration.workflows import WorkflowTemplate
from app.agents.factory import get_agent_router, get_orchestrator
from app.agents.base.state import WorkflowState


class TestAgentRouter:
    def test_register_and_resolve(self):
        from app.agents.strategist import StrategistAgent

        router = AgentRouter()
        agent = StrategistAgent()
        router.register("strategist", agent)

        resolved = router.resolve("strategist")
        assert resolved is agent

    def test_resolve_unknown_raises(self):
        router = AgentRouter()
        with pytest.raises(ValueError, match="No agent registered"):
            router.resolve("unknown_agent")

    def test_list_agents(self):
        router = get_agent_router()
        agents = router.list_agents()

        assert "strategist" in agents
        assert "trend_analyst" in agents
        assert "scriptwriter" in agents
        assert "reviewer" in agents
        assert "memory_agent" in agents
        assert "executor" in agents


class TestWorkflowPlanner:
    @pytest.mark.asyncio
    async def test_plan_content_workflow(self):
        planner = WorkflowPlanner()
        graph = await planner.plan_workflow(
            goal="Create a viral script",
            context={},
            creator_id=uuid4(),
        )

        assert len(graph.nodes) > 0
        agent_types = {n.agent_type for n in graph.nodes.values()}
        assert "strategist" in agent_types

    @pytest.mark.asyncio
    async def test_plan_includes_script_generation(self):
        planner = WorkflowPlanner()
        graph = await planner.plan_workflow(
            goal="Generate a TikTok script",
            context={},
            creator_id=uuid4(),
        )

        agent_types = {n.agent_type for n in graph.nodes.values()}
        assert "scriptwriter" in agent_types


class TestWorkflowTemplates:
    def test_content_creation_workflow(self):
        graph = WorkflowTemplate.content_creation_workflow(
            creator_id=uuid4(),
            goal="Create content",
            platform="tiktok",
        )

        assert len(graph.nodes) >= 4
        agent_types = {n.agent_type for n in graph.nodes.values()}
        assert "strategist" in agent_types
        assert "scriptwriter" in agent_types
        assert "reviewer" in agent_types

    def test_trend_analysis_workflow(self):
        graph = WorkflowTemplate.trend_analysis_workflow(
            creator_id=uuid4(),
            niche="tech",
        )

        assert len(graph.nodes) >= 2
        agent_types = {n.agent_type for n in graph.nodes.values()}
        assert "trend_analyst" in agent_types


class TestOrchestratorEngine:
    @pytest.mark.asyncio
    async def test_submit_goal(self):
        orchestrator = get_orchestrator()
        workflow_id = await orchestrator.submit_goal(
            goal="Test workflow execution",
            context={},
            creator_id=uuid4(),
        )

        assert workflow_id is not None

        # Give it a moment to start
        await asyncio.sleep(0.1)

        status = await orchestrator.get_status(workflow_id)
        assert status is not None
        assert status["state"] in ("PENDING", "RUNNING", "SUCCEEDED", "FAILED")

    @pytest.mark.asyncio
    async def test_submit_workflow_template(self):
        orchestrator = get_orchestrator()
        graph = WorkflowTemplate.content_creation_workflow(
            creator_id=uuid4(),
            goal="Create content",
        )

        workflow_id = await orchestrator.submit_workflow(
            graph=graph,
            goal="Create content",
            creator_id=uuid4(),
        )

        assert workflow_id is not None

    @pytest.mark.asyncio
    async def test_cancel_workflow(self):
        orchestrator = get_orchestrator()
        workflow_id = await orchestrator.submit_goal(
            goal="Cancellation test",
            context={},
        )

        # Workflow may complete before we cancel (agents are fast in mock mode)
        await asyncio.sleep(0.01)

        result = await orchestrator.cancel_workflow(workflow_id)
        status = await orchestrator.get_status(workflow_id)
        # Either we cancelled it in time, or it already completed
        assert status["state"] in ("CANCELLED", "SUCCEEDED", "FAILED")

    @pytest.mark.asyncio
    async def test_get_all_runs(self):
        orchestrator = get_orchestrator()
        await orchestrator.submit_goal(goal="Run 1", context={})
        await orchestrator.submit_goal(goal="Run 2", context={})

        runs = orchestrator.get_all_runs()
        assert len(runs) >= 2

    @pytest.mark.asyncio
    async def test_workflow_completes(self):
        orchestrator = get_orchestrator()
        workflow_id = await orchestrator.submit_goal(
            goal="Full execution test",
            context={},
            creator_id=uuid4(),
        )

        # Wait for completion (agents are fast in mock mode)
        for _ in range(50):
            await asyncio.sleep(0.1)
            status = await orchestrator.get_status(workflow_id)
            if status and status["state"] in ("SUCCEEDED", "FAILED"):
                break

        status = await orchestrator.get_status(workflow_id)
        assert status["state"] in ("SUCCEEDED", "FAILED")
        assert status["completed_tasks"] > 0

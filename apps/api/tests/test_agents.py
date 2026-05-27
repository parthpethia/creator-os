import pytest
import asyncio
from uuid import uuid4
from app.agents.base.agent import AgentInput, AgentOutput, BaseAgent, ThinkResult, PlanResult
from app.agents.strategist import StrategistAgent
from app.agents.trend_analyst import TrendAnalystAgent
from app.agents.scriptwriter import ScriptwriterAgent
from app.agents.reviewer import QualityReviewAgent
from app.agents.memory_agent import MemoryManagerAgent
from app.agents.executor import ExecutionAgent


@pytest.fixture
def agent_input():
    return AgentInput(
        goal="Create a viral TikTok script about AI tools",
        context={"platform": "tiktok", "niche": "tech"},
        creator_id=uuid4(),
    )


@pytest.fixture
def agent_input_with_upstream():
    return AgentInput(
        goal="Review generated content",
        context={
            "upstream_results": {
                "script_draft": {
                    "script": {
                        "hook": {"text": "Most creators get this wrong", "technique": "contrarian"},
                        "tension": {"text": "Problem statement"},
                        "value": {"text": "Solution"},
                        "cta": {"text": "Save this"},
                    },
                    "metadata": {"hook_strength": 0.85, "estimated_retention_score": 0.75},
                }
            }
        },
        creator_id=uuid4(),
    )


class TestStrategistAgent:
    @pytest.mark.asyncio
    async def test_execute(self, agent_input):
        agent = StrategistAgent()
        output = await agent.execute(agent_input)

        assert isinstance(output, AgentOutput)
        assert output.agent_id == "strategist"
        assert output.status == "SUCCEEDED"
        assert output.confidence_score > 0
        assert "roadmap" in output.result or "opportunities" in output.result

    @pytest.mark.asyncio
    async def test_think(self, agent_input):
        agent = StrategistAgent()
        result = await agent.think(agent_input)

        assert isinstance(result, ThinkResult)
        assert len(result.thoughts) > 0
        assert result.confidence > 0

    @pytest.mark.asyncio
    async def test_plan(self, agent_input):
        agent = StrategistAgent()
        result = await agent.plan(agent_input)

        assert isinstance(result, PlanResult)
        assert len(result.steps) > 0


class TestTrendAnalystAgent:
    @pytest.mark.asyncio
    async def test_execute(self, agent_input):
        agent = TrendAnalystAgent()
        output = await agent.execute(agent_input)

        assert isinstance(output, AgentOutput)
        assert output.agent_id == "trend_analyst"
        assert output.status == "SUCCEEDED"
        assert "trends" in output.result
        assert len(output.result["trends"]) > 0

    @pytest.mark.asyncio
    async def test_trend_scoring(self, agent_input):
        agent = TrendAnalystAgent()
        output = await agent.execute(agent_input)

        for trend in output.result["trends"]:
            assert "composite_score" in trend
            assert 0 <= trend["composite_score"] <= 1


class TestScriptwriterAgent:
    @pytest.mark.asyncio
    async def test_execute_short_form(self, agent_input):
        agent = ScriptwriterAgent()
        output = await agent.execute(agent_input)

        assert isinstance(output, AgentOutput)
        assert output.agent_id == "scriptwriter"
        assert output.status == "SUCCEEDED"
        assert "script" in output.result
        assert "hook" in output.result["script"]

    @pytest.mark.asyncio
    async def test_execute_long_form(self):
        input_data = AgentInput(
            goal="Create educational content",
            context={"platform": "long_form"},
            creator_id=uuid4(),
        )
        agent = ScriptwriterAgent()
        output = await agent.execute(input_data)

        assert "script" in output.result
        assert "sections" in output.result["script"] or "introduction" in output.result["script"]


class TestQualityReviewAgent:
    @pytest.mark.asyncio
    async def test_execute(self, agent_input_with_upstream):
        agent = QualityReviewAgent()
        output = await agent.execute(agent_input_with_upstream)

        assert isinstance(output, AgentOutput)
        assert output.agent_id == "reviewer"
        assert "reviews" in output.result
        assert "approval_state" in output.result
        assert output.result["approval_state"] in ("approved", "approved_with_suggestions", "revision_required")

    @pytest.mark.asyncio
    async def test_scoring(self, agent_input_with_upstream):
        agent = QualityReviewAgent()
        output = await agent.execute(agent_input_with_upstream)

        assert "overall_score" in output.result
        assert 0 <= output.result["overall_score"] <= 1


class TestMemoryManagerAgent:
    @pytest.mark.asyncio
    async def test_execute_with_upstream(self):
        input_data = AgentInput(
            goal="Store workflow learnings",
            context={
                "upstream_results": {
                    "trend_analysis": {
                        "trends": [{"name": "AI tools", "composite_score": 0.85}],
                        "top_opportunities": [{"name": "AI tools", "composite_score": 0.85}],
                    }
                }
            },
            creator_id=uuid4(),
        )
        agent = MemoryManagerAgent()
        output = await agent.execute(input_data)

        assert output.result["memories_stored"] > 0


class TestExecutionAgent:
    @pytest.mark.asyncio
    async def test_persist_results(self):
        input_data = AgentInput(
            goal="Persist results",
            context={
                "action": "persist_results",
                "upstream_results": {"strategy": {"key": "value"}},
            },
        )
        agent = ExecutionAgent()
        output = await agent.execute(input_data)

        assert output.result["status"] == "completed"
        assert output.result["action"] == "persist_results"

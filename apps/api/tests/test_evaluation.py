import pytest
from app.agents.shared.evaluation.evaluator import (
    HeuristicEvaluator,
    EnsembleEvaluator,
    EvaluationPipeline,
    EvaluationResult,
)


@pytest.fixture
def script_content():
    return {
        "script": {
            "hook": {"text": "Most creators never realize this secret about growth"},
            "tension": {"text": "Problem statement"},
            "value": {"text": "Solution framework"},
            "cta": {"text": "Save and try this today"},
        },
        "metadata": {
            "hook_strength": 0.82,
            "estimated_retention_score": 0.75,
        },
        "variations": [{"type": "viral"}, {"type": "authority"}],
        "optimization_notes": ["Note 1", "Note 2"],
    }


@pytest.fixture
def trend_content():
    return {
        "trends": [
            {"name": "AI tools", "momentum_score": 0.9, "creator_fit_score": 0.8},
            {"name": "Micro-learning", "momentum_score": 0.75, "creator_fit_score": 0.7},
        ]
    }


class TestHeuristicEvaluator:
    @pytest.mark.asyncio
    async def test_hook_strength(self, script_content):
        evaluator = HeuristicEvaluator()
        result = await evaluator.evaluate(script_content, "hook_strength")

        assert isinstance(result, EvaluationResult)
        assert 0 <= result.score <= 1
        assert result.dimension == "hook_strength"

    @pytest.mark.asyncio
    async def test_clarity(self, script_content):
        evaluator = HeuristicEvaluator()
        result = await evaluator.evaluate(script_content, "clarity")
        assert 0 <= result.score <= 1

    @pytest.mark.asyncio
    async def test_structure(self, script_content):
        evaluator = HeuristicEvaluator()
        result = await evaluator.evaluate(script_content, "structure")
        assert result.score > 0.9  # has hook, body, and cta

    @pytest.mark.asyncio
    async def test_trend_relevance(self, trend_content):
        evaluator = HeuristicEvaluator()
        result = await evaluator.evaluate(trend_content, "trend_relevance")
        assert result.score > 0.7

    @pytest.mark.asyncio
    async def test_creator_fit(self, trend_content):
        evaluator = HeuristicEvaluator()
        result = await evaluator.evaluate(trend_content, "creator_fit")
        assert result.score > 0.6


class TestEnsembleEvaluator:
    @pytest.mark.asyncio
    async def test_ensemble_combines_scores(self, script_content):
        evaluator = EnsembleEvaluator()
        result = await evaluator.evaluate(script_content, "hook_strength")

        assert result.evaluator_type == "ensemble"
        assert 0 <= result.score <= 1
        assert "Ensemble" in result.reasoning


class TestEvaluationPipeline:
    @pytest.mark.asyncio
    async def test_full_pipeline(self, script_content):
        pipeline = EvaluationPipeline()
        results = await pipeline.run(script_content)

        assert "overall_score" in results
        assert "dimension_scores" in results
        assert results["dimensions_evaluated"] > 0
        assert 0 <= results["overall_score"] <= 1

    @pytest.mark.asyncio
    async def test_custom_dimensions(self, script_content):
        pipeline = EvaluationPipeline(dimensions=["hook_strength", "clarity"])
        results = await pipeline.run(script_content)

        assert results["dimensions_evaluated"] == 2
        assert "hook_strength" in results["dimension_scores"]
        assert "clarity" in results["dimension_scores"]

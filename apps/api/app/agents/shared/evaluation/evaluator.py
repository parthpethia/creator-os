from abc import ABC, abstractmethod
from typing import Any
from uuid import UUID, uuid4
from datetime import datetime, timezone

from pydantic import BaseModel, Field


class EvaluationResult(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    evaluator_type: str
    dimension: str
    score: float
    max_score: float = 1.0
    reasoning: str = ""
    metadata: dict[str, Any] = {}
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class BaseEvaluator(ABC):
    evaluator_type: str

    @abstractmethod
    async def evaluate(
        self, content: dict[str, Any], dimension: str, context: dict[str, Any] | None = None
    ) -> EvaluationResult: ...


class HeuristicEvaluator(BaseEvaluator):
    """Rule-based evaluation using heuristic scoring functions."""

    evaluator_type = "heuristic"

    async def evaluate(
        self, content: dict[str, Any], dimension: str, context: dict[str, Any] | None = None
    ) -> EvaluationResult:
        score = self._score_dimension(content, dimension)
        return EvaluationResult(
            evaluator_type=self.evaluator_type,
            dimension=dimension,
            score=score,
            reasoning=f"Heuristic score for {dimension}: {score:.2f}",
        )

    def _score_dimension(self, content: dict[str, Any], dimension: str) -> float:
        scorer = {
            "hook_strength": self._score_hook_strength,
            "clarity": self._score_clarity,
            "structure": self._score_structure,
            "engagement_potential": self._score_engagement,
            "trend_relevance": self._score_trend_relevance,
            "creator_fit": self._score_creator_fit,
            "originality": self._score_originality,
        }.get(dimension)
        return scorer(content) if scorer else 0.5

    def _score_hook_strength(self, content: dict[str, Any]) -> float:
        hook = content.get("script", {}).get("hook", {})
        if not hook:
            return 0.3
        hook_text = hook.get("text", "") if isinstance(hook, dict) else str(hook)
        score = 0.5
        if len(hook_text) > 10:
            score += 0.1
        if any(w in hook_text.lower() for w in ["you", "most", "never", "wrong", "secret"]):
            score += 0.15
        if "?" in hook_text or "..." in hook_text:
            score += 0.1
        return min(score, 1.0)

    def _score_clarity(self, content: dict[str, Any]) -> float:
        wc = self._count_words(content)
        if 50 <= wc <= 500:
            return 0.8
        if wc < 50:
            return 0.5
        return 0.65

    @staticmethod
    def _score_structure(content: dict[str, Any]) -> float:
        script = content.get("script", {})
        has_hook = bool(script.get("hook"))
        has_body = bool(script.get("value") or script.get("sections"))
        has_cta = bool(script.get("cta"))
        return 0.33 * has_hook + 0.34 * has_body + 0.33 * has_cta

    @staticmethod
    def _score_engagement(content: dict[str, Any]) -> float:
        meta = content.get("metadata", {})
        retention = meta.get("estimated_retention_score", 0.5)
        hook = meta.get("hook_strength", 0.5)
        return (retention + hook) / 2

    @staticmethod
    def _score_trend_relevance(content: dict[str, Any]) -> float:
        trends = content.get("trends", [])
        if not trends:
            return 0.3
        return sum(t.get("momentum_score", 0) for t in trends) / len(trends)

    @staticmethod
    def _score_creator_fit(content: dict[str, Any]) -> float:
        trends = content.get("trends", [])
        if not trends:
            return 0.5
        return sum(t.get("creator_fit_score", 0.5) for t in trends) / len(trends)

    @staticmethod
    def _score_originality(content: dict[str, Any]) -> float:
        variations = content.get("variations", [])
        notes = content.get("optimization_notes", [])
        score = 0.5
        score += min(len(variations) * 0.1, 0.2)
        score += min(len(notes) * 0.05, 0.15)
        return min(score, 1.0)

    def _count_words(self, obj: Any, depth: int = 5) -> int:
        if depth == 0:
            return 0
        if isinstance(obj, str):
            return len(obj.split())
        if isinstance(obj, dict):
            return sum(self._count_words(v, depth - 1) for v in obj.values())
        if isinstance(obj, (list, tuple)):
            return sum(self._count_words(item, depth - 1) for item in obj)
        return 0


class LLMJudgeEvaluator(BaseEvaluator):
    """LLM-as-judge evaluation (uses AI service for scoring)."""

    evaluator_type = "llm_judge"

    def __init__(self, ai_service=None):
        self._ai_service = ai_service

    async def evaluate(
        self, content: dict[str, Any], dimension: str, context: dict[str, Any] | None = None
    ) -> EvaluationResult:
        # Production path: call LLM with a scoring prompt via self._ai_service
        # Proxy fallback: delegate to heuristic scorer
        heuristic = HeuristicEvaluator()
        base_result = await heuristic.evaluate(content, dimension, context)

        return EvaluationResult(
            evaluator_type=self.evaluator_type,
            dimension=dimension,
            score=base_result.score,
            reasoning=f"LLM judge assessment for {dimension} (proxy mode)",
            metadata={"model": "proxy", "prompt_tokens": 0, "completion_tokens": 0},
        )


class EnsembleEvaluator(BaseEvaluator):
    """Combines multiple evaluators with configurable weights."""

    evaluator_type = "ensemble"

    def __init__(self, evaluators: list[tuple[BaseEvaluator, float]] | None = None):
        self._evaluators = evaluators or [
            (HeuristicEvaluator(), 0.6),
            (LLMJudgeEvaluator(), 0.4),
        ]

    async def evaluate(
        self, content: dict[str, Any], dimension: str, context: dict[str, Any] | None = None
    ) -> EvaluationResult:
        weighted_score = 0.0
        total_weight = 0.0
        reasoning_parts: list[str] = []

        for evaluator, weight in self._evaluators:
            result = await evaluator.evaluate(content, dimension, context)
            weighted_score += result.score * weight
            total_weight += weight
            reasoning_parts.append(f"{evaluator.evaluator_type}={result.score:.2f}(w={weight})")

        final_score = weighted_score / total_weight if total_weight > 0 else 0.5

        return EvaluationResult(
            evaluator_type=self.evaluator_type,
            dimension=dimension,
            score=final_score,
            reasoning=f"Ensemble: {', '.join(reasoning_parts)}",
            metadata={"evaluator_count": len(self._evaluators)},
        )


class EvaluationPipeline:
    """Runs multiple evaluations across dimensions and produces aggregate scores."""

    DEFAULT_DIMENSIONS = [
        "hook_strength",
        "clarity",
        "structure",
        "engagement_potential",
        "trend_relevance",
        "creator_fit",
        "originality",
    ]

    def __init__(self, evaluator: BaseEvaluator | None = None, dimensions: list[str] | None = None):
        self._evaluator = evaluator or EnsembleEvaluator()
        self._dimensions = dimensions or self.DEFAULT_DIMENSIONS

    async def run(
        self,
        content: dict[str, Any],
        context: dict[str, Any] | None = None,
        dimensions: list[str] | None = None,
    ) -> dict[str, Any]:
        dims = dimensions or self._dimensions
        results: list[EvaluationResult] = []

        for dim in dims:
            result = await self._evaluator.evaluate(content, dim, context)
            results.append(result)

        scores = {r.dimension: r.score for r in results}
        avg_score = sum(scores.values()) / len(scores) if scores else 0.0

        return {
            "overall_score": avg_score,
            "dimension_scores": scores,
            "results": [r.model_dump() for r in results],
            "dimensions_evaluated": len(results),
            "evaluator_type": self._evaluator.evaluator_type,
        }

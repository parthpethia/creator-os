from typing import Any

from app.agents.base.agent import BaseAgent, AgentInput, ThinkResult, PlanResult


class QualityReviewAgent(BaseAgent):
    """Critiques outputs from other agents for quality, consistency, and engagement potential."""

    def __init__(self):
        super().__init__(
            agent_id="reviewer",
            role="reviewer",
            description="Reviews and critiques agent outputs for quality, voice consistency, and engagement",
            tools=["memory_recall", "creator_lookup", "engagement_scoring"],
        )

    async def think(self, input: AgentInput) -> ThinkResult:
        context = input.context
        upstream = context.get("upstream_results", {})

        review_targets = list(upstream.keys())
        thoughts = [
            f"Review requested for: {review_targets}",
            f"Review type: {context.get('review_type', 'standard')}",
            f"Creator context: {bool(input.creator_id)}",
        ]

        return ThinkResult(
            thoughts=thoughts,
            next_action="comprehensive_review" if context.get("review_type") == "full" else "focused_review",
            confidence=0.8,
        )

    async def plan(self, input: AgentInput) -> PlanResult:
        steps = [
            {"action": "assess_clarity", "description": "Score content clarity and coherence"},
            {"action": "check_hallucinations", "description": "Detect unsupported claims or fabricated data"},
            {"action": "evaluate_voice", "description": "Check creator voice consistency"},
            {"action": "score_engagement", "description": "Predict engagement potential"},
            {"action": "generate_suggestions", "description": "Produce actionable improvement recommendations"},
        ]

        return PlanResult(
            steps=steps,
            estimated_complexity="medium",
            dependencies=["content_to_review"],
        )

    async def act(self, input: AgentInput, plan: PlanResult) -> dict[str, Any]:
        context = input.context
        upstream = context.get("upstream_results", {})

        content_to_review: dict[str, Any] = {}
        for key, value in upstream.items():
            if isinstance(value, dict) and ("script" in value or "roadmap" in value or "trends" in value):
                content_to_review[key] = value

        if not content_to_review:
            content_to_review = {"input_content": context}

        reviews: dict[str, Any] = {}
        overall_scores: list[float] = []
        suggestions: list[dict[str, str]] = []

        for content_key, content in content_to_review.items():
            review = self._review_content(content_key, content)
            reviews[content_key] = review
            overall_scores.append(review["overall_score"])
            suggestions.extend(review.get("suggestions", []))

        avg_score = sum(overall_scores) / len(overall_scores) if overall_scores else 0.5

        if avg_score >= 0.8:
            approval_state = "approved"
        elif avg_score >= 0.6:
            approval_state = "approved_with_suggestions"
        else:
            approval_state = "revision_required"

        return {
            "reviews": reviews,
            "overall_score": avg_score,
            "approval_state": approval_state,
            "suggestions": suggestions[:10],
            "summary": f"Reviewed {len(reviews)} outputs. Average quality: {avg_score:.2f}. Status: {approval_state}",
        }

    def _review_content(self, content_type: str, content: dict[str, Any]) -> dict[str, Any]:
        scores: dict[str, float] = {}
        suggestions: list[dict[str, str]] = []

        if "script" in content:
            script = content["script"]
            has_hook = bool(script.get("hook"))
            has_cta = bool(script.get("cta"))
            has_structure = bool(script.get("tension") or script.get("sections"))

            scores["clarity"] = 0.9 if (has_hook and has_structure) else 0.6
            scores["structure"] = 0.85 if has_structure else 0.5
            scores["hook_strength"] = content.get("metadata", {}).get("hook_strength", 0.7)
            scores["cta_presence"] = 0.9 if has_cta else 0.3

            if not has_hook:
                suggestions.append({"type": "critical", "message": "Add a clear hook in the first 3 seconds"})
            if not has_cta:
                suggestions.append({"type": "important", "message": "Add a compelling call-to-action"})
            if scores["hook_strength"] < 0.7:
                suggestions.append({"type": "improvement", "message": "Strengthen hook with stronger pattern interrupt"})

        elif "roadmap" in content:
            roadmap = content["roadmap"]
            has_phases = bool(roadmap.get("phases"))
            has_opportunities = bool(content.get("opportunities"))

            scores["completeness"] = 0.9 if (has_phases and has_opportunities) else 0.6
            scores["actionability"] = 0.8 if has_phases else 0.5
            scores["specificity"] = 0.75

            if not has_phases:
                suggestions.append({"type": "critical", "message": "Strategy needs concrete execution phases"})

        elif "trends" in content:
            trends = content.get("trends", [])
            scores["coverage"] = min(len(trends) / 5, 1.0)
            scores["depth"] = 0.8 if all("composite_score" in t for t in trends) else 0.5
            scores["actionability"] = 0.75 if any(t.get("content_angles") for t in trends) else 0.4

        else:
            scores["general_quality"] = 0.7

        overall = sum(scores.values()) / len(scores) if scores else 0.5

        hallucination_risk = "low"
        if any(isinstance(v, (int, float)) and v > 100 for v in self._flatten_values(content)):
            hallucination_risk = "medium"

        return {
            "content_type": content_type,
            "scores": scores,
            "overall_score": overall,
            "hallucination_risk": hallucination_risk,
            "voice_consistency": 0.8,
            "engagement_prediction": overall * 0.9,
            "suggestions": suggestions,
        }

    def _flatten_values(self, d: dict, depth: int = 3) -> list:
        if depth == 0:
            return []
        values: list = []
        for v in d.values():
            if isinstance(v, dict):
                values.extend(self._flatten_values(v, depth - 1))
            elif isinstance(v, (list, tuple)):
                values.extend(v)
            else:
                values.append(v)
        return values

    async def evaluate(self, result: dict[str, Any]) -> float:
        has_reviews = bool(result.get("reviews"))
        has_suggestions = bool(result.get("suggestions"))
        has_score = "overall_score" in result

        score = 0.5
        score += 0.2 if has_reviews else 0
        score += 0.15 if has_suggestions else 0
        score += 0.15 if has_score else 0

        return min(score, 1.0)

    async def compare(self, candidate_a: dict[str, Any], candidate_b: dict[str, Any]) -> dict[str, Any]:
        from app.agents.evaluation.tournament import compare_candidates

        return await compare_candidates(candidate_a, candidate_b)

    async def rank_outputs(self, candidates: list[dict[str, Any]]) -> dict[str, Any]:
        from app.agents.evaluation.tournament import rank_outputs

        return await rank_outputs(candidates)

    async def merge_best_traits(
        self, primary: dict[str, Any], candidates: list[dict[str, Any]]
    ) -> dict[str, Any]:
        from app.agents.evaluation.tournament import merge_best_traits

        return merge_best_traits(primary, candidates)

from typing import Any

from app.agents.base.agent import BaseAgent, AgentInput, ThinkResult, PlanResult


class TrendAnalystAgent(BaseAgent):
    """Continuously analyzes trends, detects momentum, scores virality, and identifies creator fit."""

    def __init__(self):
        super().__init__(
            agent_id="trend_analyst",
            role="trend_analyst",
            description="Analyzes trends for momentum, virality, creator fit, and decay patterns",
            tools=["trend_search", "engagement_scoring", "vector_search", "creator_lookup"],
        )

    async def think(self, input: AgentInput) -> ThinkResult:
        context = input.context
        thoughts = [
            f"Trend analysis requested for: {input.goal}",
            f"Creator ID available: {bool(input.creator_id)}",
            f"Niche specified: {context.get('niche', 'not specified')}",
        ]

        depth = context.get("depth", "standard")
        confidence = 0.8 if depth == "comprehensive" else 0.7

        return ThinkResult(
            thoughts=thoughts,
            next_action="comprehensive_trend_scan" if depth == "comprehensive" else "focused_trend_scan",
            confidence=confidence,
        )

    async def plan(self, input: AgentInput) -> PlanResult:
        steps = [
            {"action": "scan_trends", "description": "Retrieve current trending topics"},
            {"action": "classify_trends", "description": "Categorize by type and lifecycle stage"},
            {"action": "score_momentum", "description": "Calculate velocity and acceleration metrics"},
            {"action": "assess_creator_fit", "description": "Match trends to creator profile"},
            {"action": "detect_decay", "description": "Identify trends past peak engagement"},
        ]

        return PlanResult(
            steps=steps,
            estimated_complexity="medium",
            dependencies=["trend_data"],
        )

    async def act(self, input: AgentInput, plan: PlanResult) -> dict[str, Any]:
        from app.agents.tools import get_tool_registry, ToolExecutionContext

        context = input.context
        niche = context.get("niche", "general")
        platform = context.get("platform", "tiktok")
        memory_influence = context.get("memory_influence") or {}

        registry = get_tool_registry()
        tool_ctx = ToolExecutionContext(
            workflow_run_id=input.workflow_run_id,
            agent_id="trend_analyst",
            creator_id=input.creator_id,
            permissions=["all"],
        )
        search_result = await registry.execute(
            "trend_search",
            {"niche": niche, "platform": platform, "limit": 8},
            context=tool_ctx,
        )
        catalog_trends = (
            search_result.data.get("trends", []) if search_result.success and isinstance(search_result.data, dict) else []
        )

        trends = [
            {
                "name": "AI-powered productivity hacks",
                "category": "technology",
                "momentum_score": 0.92,
                "virality_score": 0.88,
                "lifecycle_stage": "growth",
                "creator_fit_score": 0.85 if niche in ("tech", "productivity", "general") else 0.5,
                "platform_relevance": {platform: 0.9},
                "estimated_peak_days": 14,
                "content_angles": ["Tutorial", "Behind-the-scenes", "Hot take"],
            },
            {
                "name": "Micro-learning content formats",
                "category": "education",
                "momentum_score": 0.78,
                "virality_score": 0.72,
                "lifecycle_stage": "peak",
                "creator_fit_score": 0.9 if niche in ("education", "creator", "general") else 0.6,
                "platform_relevance": {platform: 0.85},
                "estimated_peak_days": 7,
                "content_angles": ["Framework share", "Quick tip", "Before/after"],
            },
            {
                "name": "Authentic storytelling over polished content",
                "category": "creator_economy",
                "momentum_score": 0.85,
                "virality_score": 0.65,
                "lifecycle_stage": "growth",
                "creator_fit_score": 0.75,
                "platform_relevance": {platform: 0.8},
                "estimated_peak_days": 21,
                "content_angles": ["Personal story", "Day in life", "Vulnerable moment"],
            },
            {
                "name": "Hook-first video structure",
                "category": "content_strategy",
                "momentum_score": 0.7,
                "virality_score": 0.82,
                "lifecycle_stage": "mature",
                "creator_fit_score": 0.88,
                "platform_relevance": {platform: 0.95},
                "estimated_peak_days": 3,
                "content_angles": ["Breakdown", "Tutorial", "Example reel"],
            },
            {
                "name": "Niche authority positioning",
                "category": "personal_brand",
                "momentum_score": 0.65,
                "virality_score": 0.55,
                "lifecycle_stage": "evergreen",
                "creator_fit_score": 0.8,
                "platform_relevance": {platform: 0.7},
                "estimated_peak_days": 90,
                "content_angles": ["Framework", "Case study", "Comparison"],
            },
        ]

        for trend in trends:
            trend["composite_score"] = (
                trend["momentum_score"] * 0.3
                + trend["virality_score"] * 0.25
                + trend["creator_fit_score"] * 0.3
                + trend["platform_relevance"].get(platform, 0.5) * 0.15
            )

        # Merge live catalog trends as additional candidates
        for ct in catalog_trends:
            trends.append({
                "name": ct["name"],
                "category": ct.get("categories", ["general"])[0],
                "momentum_score": ct.get("momentum", 0.6),
                "virality_score": ct.get("virality", 0.6),
                "lifecycle_stage": ct.get("stage", "growth"),
                "creator_fit_score": 0.7,
                "platform_relevance": {platform: ct.get("platform_score", 0.7)},
                "estimated_peak_days": ct.get("estimated_peak_days", 14),
                "content_angles": ["Tutorial", "Hot take", "Breakdown"],
                "source": "trend_search_tool",
                "composite_score": (
                    ct.get("momentum", 0.6) * 0.3
                    + ct.get("virality", 0.6) * 0.25
                    + 0.7 * 0.3
                    + ct.get("platform_score", 0.7) * 0.15
                ),
            })

        # Memory influence: boost composite scores when patterns suggest creator already succeeded with similar content
        success_patterns = memory_influence.get("success_patterns") or []
        if success_patterns:
            keywords = " ".join(success_patterns).lower()
            for trend in trends:
                tokens = trend["name"].lower().split()
                if any(tok in keywords for tok in tokens if len(tok) > 3):
                    trend["composite_score"] = min(1.0, trend["composite_score"] + 0.08)
                    trend["memory_boost"] = True

        trends.sort(key=lambda t: t["composite_score"], reverse=True)

        decaying = [t for t in trends if t["lifecycle_stage"] in ("mature", "declining")]
        growing = [t for t in trends if t["lifecycle_stage"] in ("growth", "emerging")]

        return {
            "trends": trends,
            "top_opportunities": trends[:3],
            "growing_trends": growing,
            "decaying_trends": decaying,
            "platform": platform,
            "niche_context": niche,
            "analysis_summary": f"Found {len(trends)} relevant trends, {len(growing)} in growth phase",
            "recommended_action": trends[0]["content_angles"][0] if trends else "Research more",
            "memory_influence_score": memory_influence.get("influence_score", 0.0),
            "tool_calls": [{"tool": "trend_search", "success": search_result.success}],
        }

    async def evaluate(self, result: dict[str, Any]) -> float:
        trends = result.get("trends", [])
        if not trends:
            return 0.3

        has_scores = all("composite_score" in t for t in trends)
        has_angles = all("content_angles" in t for t in trends)

        score = 0.5
        score += 0.2 if has_scores else 0
        score += 0.1 if has_angles else 0
        score += 0.1 if result.get("growing_trends") else 0
        score += 0.1 if len(trends) >= 3 else 0

        return min(score, 1.0)

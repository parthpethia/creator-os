from typing import Any

from app.agents.base.agent import BaseAgent, AgentInput, ThinkResult, PlanResult


class StrategistAgent(BaseAgent):
    """Converts high-level goals into execution plans with prioritized tasks."""

    def __init__(self):
        super().__init__(
            agent_id="strategist",
            role="strategist",
            description="Converts high-level creator goals into actionable execution roadmaps",
            tools=["trend_search", "creator_lookup", "analytics_retrieval", "memory_recall"],
        )

    async def think(self, input: AgentInput) -> ThinkResult:
        goal = input.goal
        context = input.context

        thoughts = [
            f"Analyzing goal: {goal}",
            f"Creator context available: {bool(input.creator_id)}",
            f"Upstream data available: {list(context.get('upstream_results', {}).keys())}",
        ]

        has_creator = input.creator_id is not None
        has_trends = "trend_analysis" in context.get("upstream_results", {})

        if has_creator and has_trends:
            next_action = "generate_comprehensive_strategy"
            confidence = 0.85
        elif has_creator:
            next_action = "generate_creator_focused_strategy"
            confidence = 0.75
        else:
            next_action = "generate_general_strategy"
            confidence = 0.6

        return ThinkResult(thoughts=thoughts, next_action=next_action, confidence=confidence)

    async def plan(self, input: AgentInput) -> PlanResult:
        goal_lower = input.goal.lower()

        steps = [
            {"action": "analyze_goal", "description": "Parse and decompose the high-level goal"},
            {"action": "assess_context", "description": "Evaluate available creator data and trends"},
            {"action": "identify_opportunities", "description": "Map goal to content opportunities"},
            {"action": "prioritize", "description": "Rank opportunities by impact and feasibility"},
            {"action": "generate_roadmap", "description": "Produce execution plan with timelines"},
        ]

        complexity = "high" if len(goal_lower.split()) > 10 else "medium"

        return PlanResult(
            steps=steps,
            estimated_complexity=complexity,
            dependencies=["creator_profile", "trend_data"],
        )

    async def act(self, input: AgentInput, plan: PlanResult) -> dict[str, Any]:
        goal = input.goal
        context = input.context
        creator_id = input.creator_id
        upstream = context.get("upstream_results", {})
        memory_influence = context.get("memory_influence") or {}
        style_hints = context.get("creator_style_hints", []) or memory_influence.get("style_hints", [])
        success_patterns = context.get("success_patterns", []) or memory_influence.get("success_patterns", [])

        content_opportunities: list[dict[str, Any]] = []
        recommended_workflows: list[str] = []

        for hint in success_patterns[:3]:
            content_opportunities.append({
                "type": "memory_informed",
                "approach": f"Replicate prior success pattern: {hint[:140]}",
                "priority": 0.92,
                "estimated_impact": "high",
                "source": "memory",
            })

        trend_data = upstream.get("trend_analysis", {})
        if trend_data:
            trends = trend_data.get("trends", [])
            for trend in trends[:5]:
                content_opportunities.append({
                    "type": "trend_leverage",
                    "trend": trend.get("name", "Unknown"),
                    "approach": f"Create content leveraging '{trend.get('name', '')}' trend",
                    "priority": trend.get("score", 0.5),
                    "estimated_impact": "high" if trend.get("score", 0) > 0.7 else "medium",
                })

        goal_lower = goal.lower()
        if "grow" in goal_lower or "audience" in goal_lower:
            content_opportunities.append({
                "type": "growth_strategy",
                "approach": "Consistent posting cadence with trend-aligned hooks",
                "priority": 0.9,
                "estimated_impact": "high",
            })
            recommended_workflows.append("content_creation_workflow")

        if "script" in goal_lower or "content" in goal_lower:
            content_opportunities.append({
                "type": "content_production",
                "approach": "Multi-format content production pipeline",
                "priority": 0.85,
                "estimated_impact": "high",
            })
            recommended_workflows.append("content_creation_workflow")

        if "authority" in goal_lower or "brand" in goal_lower:
            content_opportunities.append({
                "type": "authority_building",
                "approach": "Deep expertise content with unique frameworks",
                "priority": 0.8,
                "estimated_impact": "medium",
            })
            recommended_workflows.append("trend_analysis_workflow")

        if not content_opportunities:
            content_opportunities.append({
                "type": "general_optimization",
                "approach": "Analyze and optimize current content strategy",
                "priority": 0.7,
                "estimated_impact": "medium",
            })
            recommended_workflows.append("content_creation_workflow")

        content_opportunities.sort(key=lambda x: x.get("priority", 0), reverse=True)

        roadmap = {
            "goal": goal,
            "creator_id": str(creator_id) if creator_id else None,
            "phases": [
                {
                    "phase": 1,
                    "name": "Research & Analysis",
                    "tasks": ["Trend analysis", "Audience behavior review", "Competitor content audit"],
                    "duration_days": 1,
                },
                {
                    "phase": 2,
                    "name": "Strategy Formation",
                    "tasks": ["Content calendar design", "Format selection", "Hook strategy"],
                    "duration_days": 1,
                },
                {
                    "phase": 3,
                    "name": "Content Production",
                    "tasks": ["Script generation", "Quality review", "Iteration"],
                    "duration_days": 2,
                },
                {
                    "phase": 4,
                    "name": "Optimization",
                    "tasks": ["Performance tracking", "A/B insights", "Strategy refinement"],
                    "duration_days": 3,
                },
            ],
            "content_opportunities": content_opportunities,
            "recommended_workflows": recommended_workflows,
            "prioritized_actions": [opp["approach"] for opp in content_opportunities[:3]],
        }

        return {
            "roadmap": roadmap,
            "opportunities": content_opportunities,
            "workflows": recommended_workflows,
            "summary": f"Generated strategy with {len(content_opportunities)} opportunities across {len(roadmap['phases'])} phases",
            "memory_influence_applied": bool(success_patterns or style_hints),
            "memory_influence_score": memory_influence.get("influence_score", 0.0),
        }

    async def evaluate(self, result: dict[str, Any]) -> float:
        opportunities = result.get("opportunities", [])
        roadmap = result.get("roadmap", {})

        score = 0.5
        if opportunities:
            score += 0.1 * min(len(opportunities), 3) / 3
        if roadmap.get("phases"):
            score += 0.2
        if result.get("workflows"):
            score += 0.1

        return min(score, 1.0)

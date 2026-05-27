from typing import Any

from app.agents.base.agent import BaseAgent, AgentInput, ThinkResult, PlanResult


class ScriptwriterAgent(BaseAgent):
    """Generates platform-specific scripts with hook optimization, pacing, emotional arcs, and CTAs."""

    def __init__(self):
        super().__init__(
            agent_id="scriptwriter",
            role="scriptwriter",
            description="Generates optimized scripts for short and long-form content platforms",
            tools=["script_generation", "creator_lookup", "memory_recall", "trend_search"],
        )

    async def think(self, input: AgentInput) -> ThinkResult:
        context = input.context
        platform = context.get("platform", "tiktok")
        mode = context.get("mode", "create")

        thoughts = [
            f"Script generation for platform: {platform}",
            f"Mode: {mode}",
            f"Creator context: {bool(input.creator_id)}",
            f"Upstream strategy available: {bool(context.get('upstream_results', {}).get('content_strategy'))}",
        ]

        confidence = 0.75 if mode == "create" else 0.8

        return ThinkResult(
            thoughts=thoughts,
            next_action=f"{mode}_script_for_{platform}",
            confidence=confidence,
        )

    async def plan(self, input: AgentInput) -> PlanResult:
        platform = input.context.get("platform", "tiktok")

        if platform in ("tiktok", "reels", "shorts"):
            steps = [
                {"action": "design_hook", "description": "Craft attention-grabbing opening (0-3 seconds)"},
                {"action": "build_tension", "description": "Create curiosity gap or problem statement"},
                {"action": "deliver_value", "description": "Core insight or transformation moment"},
                {"action": "craft_cta", "description": "Design compelling call-to-action"},
                {"action": "optimize_pacing", "description": "Ensure retention-optimized flow"},
            ]
        else:
            steps = [
                {"action": "outline_structure", "description": "Build long-form content architecture"},
                {"action": "design_hook", "description": "Opening segment hook"},
                {"action": "build_sections", "description": "Develop each content section"},
                {"action": "add_transitions", "description": "Create flow between sections"},
                {"action": "craft_conclusion", "description": "Summarize and CTA"},
            ]

        return PlanResult(
            steps=steps,
            estimated_complexity="medium",
            dependencies=["strategy", "trends", "creator_voice"],
        )

    async def act(self, input: AgentInput, plan: PlanResult) -> dict[str, Any]:
        from app.agents.tools import get_tool_registry, ToolExecutionContext

        context = input.context
        platform = context.get("platform", "tiktok")
        goal = input.goal
        upstream = context.get("upstream_results", {})
        memory_influence = context.get("memory_influence") or {}
        style_hints = context.get("creator_style_hints", []) or memory_influence.get("style_hints", [])

        strategy = upstream.get("content_strategy", upstream.get("strategic_planning", {}))
        trends = upstream.get("trend_research", upstream.get("trend_analysis", {}))

        top_trend_obj = (trends.get("top_opportunities") or trends.get("trends") or [{}])[0]
        top_trend = top_trend_obj.get("name", "") if isinstance(top_trend_obj, dict) else ""

        registry = get_tool_registry()
        tool_ctx = ToolExecutionContext(
            workflow_run_id=input.workflow_run_id,
            agent_id="scriptwriter",
            creator_id=input.creator_id,
            permissions=["all"],
            metadata={"platform": platform},
        )

        creator_voice = {
            "style_descriptor": style_hints[0] if style_hints else "",
        }

        tool_result = await registry.execute(
            "generate_script",
            {
                "platform": platform,
                "topic": top_trend or goal,
                "trend": top_trend_obj,
                "creator_voice": creator_voice,
            },
            context=tool_ctx,
        )

        if tool_result.success and isinstance(tool_result.data, dict):
            base_payload = tool_result.data
        elif platform in ("tiktok", "reels", "shorts"):
            base_payload = self._generate_short_form(goal, top_trend, strategy, platform)
        else:
            base_payload = self._generate_long_form(goal, top_trend, strategy)

        base_payload["memory_influence_applied"] = bool(style_hints)
        base_payload["memory_influence_score"] = memory_influence.get("influence_score", 0.0)
        base_payload.setdefault("optimization_notes", []).extend(
            [
                f"Style influence: {hint[:100]}" for hint in style_hints[:2]
            ]
        )
        if platform in ("tiktok", "reels", "shorts") and "variations" not in base_payload:
            base_payload["variations"] = [
                {
                    "type": "viral_variant",
                    "hook": "I've helped 200+ creators grow and they ALL make this mistake.",
                    "change": "Social proof opener instead of contrarian",
                },
                {
                    "type": "authority_variant",
                    "hook": "After analyzing 10,000 viral videos, here's the pattern nobody talks about.",
                    "change": "Data authority opener",
                },
            ]
        return base_payload

    def _generate_short_form(
        self, goal: str, trend: str, strategy: dict, platform: str
    ) -> dict[str, Any]:
        trend_hook = f" about {trend}" if trend else ""

        return {
            "format": platform,
            "duration_target": "30-60 seconds",
            "script": {
                "hook": {
                    "text": f"Most creators are doing this wrong{trend_hook} — here's what actually works.",
                    "duration": "0-3 seconds",
                    "technique": "contrarian_opener",
                    "retention_note": "Pattern interrupt + curiosity gap",
                },
                "tension": {
                    "text": "They focus on quantity over strategic positioning. The algorithm doesn't reward effort — it rewards relevance.",
                    "duration": "3-10 seconds",
                    "technique": "problem_reframe",
                },
                "value": {
                    "text": "The framework is simple: 1) Identify your unique angle. 2) Match it to what's trending NOW. 3) Package it in the format your audience already engages with.",
                    "duration": "10-25 seconds",
                    "technique": "structured_insight",
                },
                "cta": {
                    "text": "Save this and try it on your next post. Comment 'FRAMEWORK' and I'll send you the full template.",
                    "duration": "25-30 seconds",
                    "technique": "value_exchange_cta",
                },
            },
            "metadata": {
                "estimated_retention_score": 0.78,
                "hook_strength": 0.85,
                "emotional_arc": ["curiosity", "frustration", "clarity", "motivation"],
                "pacing": "fast_open_steady_close",
                "word_count": 89,
                "reading_time_seconds": 32,
            },
            "optimization_notes": [
                "Hook uses contrarian pattern for immediate pattern interrupt",
                "Value section uses numbered framework for easy retention",
                "CTA provides immediate action + future value exchange",
            ],
            "variations": [
                {
                    "type": "viral_variant",
                    "hook": "I've helped 200+ creators grow and they ALL make this mistake.",
                    "change": "Social proof opener instead of contrarian",
                },
                {
                    "type": "authority_variant",
                    "hook": "After analyzing 10,000 viral videos, here's the pattern nobody talks about.",
                    "change": "Data authority opener",
                },
            ],
        }

    def _generate_long_form(
        self, goal: str, trend: str, strategy: dict
    ) -> dict[str, Any]:
        return {
            "format": "long_form",
            "duration_target": "8-12 minutes",
            "script": {
                "hook": {
                    "text": "What if everything you believed about content strategy was optimized for the wrong metric?",
                    "duration": "0-30 seconds",
                    "technique": "paradigm_challenge",
                },
                "introduction": {
                    "text": "Today I'm going to break down the exact system I use to consistently create content that builds authority AND reaches new audiences.",
                    "duration": "30-60 seconds",
                    "technique": "promise_and_roadmap",
                },
                "sections": [
                    {
                        "title": "The Problem",
                        "content": "Most creators optimize for views. But views without positioning are just noise.",
                        "duration": "60-180 seconds",
                    },
                    {
                        "title": "The Framework",
                        "content": "Strategic content operates on three levels: Hook architecture, Value density, and Positioning clarity.",
                        "duration": "180-360 seconds",
                    },
                    {
                        "title": "Implementation",
                        "content": "Here's how to apply this to your next piece of content, step by step.",
                        "duration": "360-540 seconds",
                    },
                ],
                "conclusion": {
                    "text": "The creators who win aren't louder — they're more strategically positioned. Start with one piece this week.",
                    "duration": "540-600 seconds",
                    "technique": "reframe_and_challenge",
                },
                "cta": {
                    "text": "If this framework clicked, subscribe for the next video where I break down the hook architecture system in detail.",
                    "technique": "content_series_hook",
                },
            },
            "metadata": {
                "estimated_retention_score": 0.65,
                "hook_strength": 0.8,
                "emotional_arc": ["curiosity", "recognition", "insight", "empowerment", "motivation"],
                "pacing": "deliberate_with_escalation",
                "word_count": 420,
                "reading_time_seconds": 480,
            },
            "chapter_markers": [
                {"time": "0:00", "title": "The Hook"},
                {"time": "0:30", "title": "Introduction"},
                {"time": "1:00", "title": "The Problem"},
                {"time": "3:00", "title": "The Framework"},
                {"time": "6:00", "title": "Implementation"},
                {"time": "9:00", "title": "Conclusion & Next Steps"},
            ],
        }

    async def reflect(self, input: AgentInput, result: dict[str, Any]) -> dict[str, Any]:
        script = result.get("script", {})
        metadata = result.get("metadata", {})

        issues: list[str] = []
        if metadata.get("hook_strength", 0) < 0.7:
            issues.append("Hook strength below threshold - needs stronger opening")
        if metadata.get("estimated_retention_score", 0) < 0.6:
            issues.append("Retention score low - pacing may need adjustment")
        if not result.get("cta") and not script.get("cta"):
            issues.append("Missing CTA - add clear call to action")

        approved = len(issues) == 0
        return {
            "approved": approved,
            "result": result,
            "feedback": "; ".join(issues) if issues else None,
        }

    async def evaluate(self, result: dict[str, Any]) -> float:
        metadata = result.get("metadata", {})

        score = 0.5
        hook_strength = metadata.get("hook_strength", 0)
        retention = metadata.get("estimated_retention_score", 0)

        score += hook_strength * 0.25
        score += retention * 0.15
        if result.get("variations"):
            score += 0.05
        if result.get("optimization_notes"):
            score += 0.05

        return min(score, 1.0)

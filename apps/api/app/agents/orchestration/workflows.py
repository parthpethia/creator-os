from uuid import UUID

from app.agents.orchestration.task_graph import TaskGraph


class WorkflowTemplate:
    """Predefined workflow patterns."""

    @staticmethod
    def content_creation_workflow(
        creator_id: UUID, goal: str, platform: str = "tiktok"
    ) -> TaskGraph:
        graph = TaskGraph()

        strategy_id = graph.add_task(
            name="content_strategy",
            agent_type="strategist",
            input_data={"goal": goal, "creator_id": str(creator_id), "platform": platform},
            priority=10,
        )

        trend_id = graph.add_task(
            name="trend_research",
            agent_type="trend_analyst",
            input_data={"creator_id": str(creator_id), "platform": platform},
            priority=9,
        )

        script_id = graph.add_task(
            name="script_draft",
            agent_type="scriptwriter",
            input_data={"creator_id": str(creator_id), "platform": platform, "goal": goal},
            dependencies=[strategy_id, trend_id],
            priority=8,
        )

        review_id = graph.add_task(
            name="quality_review",
            agent_type="reviewer",
            input_data={"review_type": "full"},
            dependencies=[script_id],
            priority=7,
        )

        graph.add_task(
            name="finalize_and_store",
            agent_type="executor",
            input_data={"action": "persist_results"},
            dependencies=[review_id],
            priority=5,
        )

        return graph

    @staticmethod
    def trend_analysis_workflow(creator_id: UUID, niche: str) -> TaskGraph:
        graph = TaskGraph()

        trend_id = graph.add_task(
            name="deep_trend_analysis",
            agent_type="trend_analyst",
            input_data={"creator_id": str(creator_id), "niche": niche, "depth": "comprehensive"},
            priority=10,
        )

        strategy_id = graph.add_task(
            name="opportunity_mapping",
            agent_type="strategist",
            input_data={
                "goal": f"Map content opportunities in {niche}",
                "creator_id": str(creator_id),
            },
            dependencies=[trend_id],
            priority=8,
        )

        graph.add_task(
            name="store_insights",
            agent_type="memory_agent",
            input_data={"goal": "Store trend insights for future reference"},
            dependencies=[strategy_id],
            priority=3,
        )

        return graph

    @staticmethod
    def review_and_improve_workflow(creator_id: UUID, script_id: UUID) -> TaskGraph:
        graph = TaskGraph()

        review_id = graph.add_task(
            name="comprehensive_review",
            agent_type="reviewer",
            input_data={"creator_id": str(creator_id), "script_id": str(script_id)},
            priority=10,
        )

        rewrite_id = graph.add_task(
            name="script_improvement",
            agent_type="scriptwriter",
            input_data={
                "creator_id": str(creator_id),
                "mode": "improve",
                "script_id": str(script_id),
            },
            dependencies=[review_id],
            priority=8,
        )

        graph.add_task(
            name="final_review",
            agent_type="reviewer",
            input_data={"review_type": "final_check"},
            dependencies=[rewrite_id],
            priority=6,
        )

        return graph

from typing import Any
from uuid import UUID

from app.agents.orchestration.task_graph import TaskGraph


class WorkflowPlanner:
    """Decomposes a high-level goal into a task DAG.

    Uses heuristic routing. For complex goals, the StrategistAgent
    is invoked first to produce a detailed plan.
    """

    async def plan_workflow(
        self, goal: str, context: dict[str, Any], creator_id: UUID | None = None
    ) -> TaskGraph:
        from app.agents.optimization.orchestration_tuning import get_orchestration_tuning
        from app.agents.optimization.planning_optimizer import get_planning_optimizer

        graph = TaskGraph()
        goal_lower = goal.lower()
        weights = get_orchestration_tuning().merge_weights(context)
        hints = get_planning_optimizer().optimize_dag_hints(goal, creator_id=creator_id)

        strategist_id = graph.add_task(
            name="strategic_planning",
            agent_type="strategist",
            input_data={
                "goal": goal,
                "creator_id": str(creator_id) if creator_id else None,
                "planning_hints": hints,
                **context,
            },
            priority=int(10 * weights.get("strategist_priority", 1.0)),
        )

        trend_id = graph.add_task(
            name="trend_analysis",
            agent_type="trend_analyst",
            input_data={
                "goal": goal,
                "creator_id": str(creator_id) if creator_id else None,
                "planning_hints": hints,
            },
            priority=int(8 * weights.get("trend_priority", 1.0)),
        )

        if any(kw in goal_lower for kw in ["script", "content", "write", "create", "generate"]):
            script_id = graph.add_task(
                name="script_generation",
                agent_type="scriptwriter",
                input_data={
                    "goal": goal,
                    "creator_id": str(creator_id) if creator_id else None,
                },
                dependencies=[strategist_id, trend_id],
                priority=int(7 * weights.get("script_priority", 1.0)),
            )

            graph.add_task(
                name="quality_review",
                agent_type="reviewer",
                input_data={
                    "goal": "Review generated script for quality",
                    "review_depth": hints.get("review_depth", "standard"),
                },
                dependencies=[script_id],
                priority=int(6 * weights.get("review_depth", 1.0)),
            )

        all_task_ids = list(graph.nodes.keys())
        graph.add_task(
            name="memory_update",
            agent_type="memory_agent",
            input_data={"goal": "Store workflow learnings in memory"},
            dependencies=all_task_ids,
            priority=1,
        )

        return graph

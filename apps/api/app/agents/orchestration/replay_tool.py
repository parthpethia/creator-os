"""Replay tool for reconstructing workflow execution state purely from append-only event streams."""

from __future__ import annotations

import sys
import json
import logging
from typing import Any
from uuid import UUID

from app.repos.orchestration_repo import OrchestrationRepository

logger = logging.getLogger(__name__)


class WorkflowReplayer:
    """Reconstructs workflow state from an ordered stream of execution events."""

    def __init__(self, repo: OrchestrationRepository | None = None) -> None:
        self.repo = repo or OrchestrationRepository()

    def replay_events(self, events: list[dict[str, Any]]) -> dict[str, Any]:
        """Reconstruct workflow state from an event dictionary list.

        Sufficient to reconstruct goal, status, completed task count, outputs, and timeline.
        """
        state = {
            "workflow_id": None,
            "goal": "Unknown",
            "status": "UNKNOWN",
            "task_count": 0,
            "completed_tasks": 0,
            "failed_tasks": 0,
            "tasks": {},
            "events_processed": 0,
            "outputs": {},
            "final_verdict": None,
        }

        for ev in events:
            state["events_processed"] += 1
            event_type = ev.get("event_type") or ev.get("type") or ""
            data = ev.get("data") or ev.get("details") or {}

            if "workflow_run_id" in ev:
                state["workflow_id"] = ev["workflow_run_id"]

            if event_type in ("workflow_created", "workflow_started"):
                state["goal"] = data.get("goal", state["goal"])
                state["task_count"] = data.get("task_count", state["task_count"])
                state["status"] = "IN_PROGRESS"

            elif event_type == "task_started":
                tid = str(data.get("task_id") or ev.get("task_id") or f"task_{state['events_processed']}")
                state["tasks"][tid] = {
                    "name": data.get("task_name", "task"),
                    "agent_type": data.get("agent_type", "unknown"),
                    "state": "RUNNING",
                }

            elif event_type == "task_completed":
                tid = str(data.get("task_id") or ev.get("task_id") or f"task_{state['events_processed']}")
                state["completed_tasks"] += 1
                state["tasks"][tid] = {
                    "name": data.get("task_name", "task"),
                    "agent_type": data.get("agent_type", "unknown"),
                    "state": "SUCCEEDED",
                    "result": data.get("result"),
                }

            elif event_type == "task_failed":
                tid = str(data.get("task_id") or ev.get("task_id") or f"task_{state['events_processed']}")
                state["failed_tasks"] += 1
                state["tasks"][tid] = {
                    "name": data.get("task_name", "task"),
                    "agent_type": data.get("agent_type", "unknown"),
                    "state": "FAILED",
                    "error": data.get("error"),
                }

            elif event_type == "workflow_completed":
                state["status"] = "SUCCEEDED"
                state["outputs"] = data.get("outputs", {})

            elif event_type == "workflow_failed":
                state["status"] = "FAILED"

            elif event_type == "review_verdict":
                state["final_verdict"] = data.get("verdict")

        return state

    async def replay_workflow(self, workflow_id: UUID) -> dict[str, Any]:
        """Fetch execution trace events for a workflow_id from Supabase and replay state."""
        events = await self.repo.get_execution_traces(workflow_id)
        if not events:
            # Fallback to checking workflow run + tasks
            db_run = await self.repo.get_workflow_run(workflow_id)
            if db_run:
                tasks = await self.repo.get_agent_tasks(workflow_id)
                events = [
                    {"event_type": "workflow_created", "data": {"goal": db_run.get("goal")}},
                ]
                for t in tasks:
                    events.append({
                        "event_type": "task_completed" if t.get("state") == "succeeded" else "task_failed",
                        "data": {"task_id": t["id"], "task_name": t.get("name"), "result": t.get("result")},
                    })
                if db_run.get("state") == "succeeded":
                    events.append({"event_type": "workflow_completed", "data": {"outputs": db_run.get("outputs")}})

        reconstructed = self.replay_events(events)
        reconstructed["workflow_id"] = str(workflow_id)
        return reconstructed


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python -m app.agents.orchestration.replay_tool <workflow_id>")
        sys.exit(1)

    import asyncio
    wf_id_str = sys.argv[1]
    wf_id = UUID(wf_id_str)
    replayer = WorkflowReplayer()
    state = asyncio.run(replayer.replay_workflow(wf_id))
    print(json.dumps(state, indent=2))


if __name__ == "__main__":
    main()

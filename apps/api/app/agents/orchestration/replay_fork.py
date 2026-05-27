"""Sprint 10: Replay and fork workflows without re-running orchestration core."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from app.agents.orchestration.execution_store import (
    BranchKind,
    get_execution_store,
)
from app.agents.orchestration.review_loop import ReviewThresholds
from app.agents.policy import WorkflowBudget


class ReplayForkService:
    def __init__(self, runtime) -> None:
        self._runtime = runtime
        self._store = get_execution_store()

    def replay(self, workflow_id: UUID) -> dict[str, Any]:
        run = self._runtime.get_run(workflow_id)
        if run and not self._store.latest_snapshot(workflow_id):
            self._store.capture_from_run(run)
        payload = self._store.replay_payload(workflow_id)
        if payload:
            return payload
        if not run:
            raise ValueError("Workflow not found")
        self._store.capture_from_run(run)
        return self._store.replay_payload(workflow_id) or {}

    async def fork(
        self,
        workflow_id: UUID,
        *,
        fork_from_event_index: int | None = None,
        overrides: dict[str, Any] | None = None,
        re_execute: bool = True,
    ) -> UUID:
        run = self._runtime.get_run(workflow_id)
        if not run:
            raise ValueError("Workflow not found")
        snap = self._store.latest_snapshot(workflow_id) or self._store.capture_from_run(run)

        root_id = UUID(snap.lineage.get("root_workflow_id") or str(workflow_id))
        ctx = dict(snap.context)
        ctx["parent_workflow_id"] = str(workflow_id)
        ctx["root_workflow_id"] = str(root_id)
        ctx["fork_from_event_index"] = fork_from_event_index
        ctx["fork_overrides"] = overrides or {}
        ctx["fork_snapshot_id"] = str(snap.id)

        ov = overrides or {}
        if "goal" in ov:
            goal = str(ov["goal"])
        else:
            goal = run.goal
        if "context" in ov and isinstance(ov["context"], dict):
            ctx.update(ov["context"])

        budget = WorkflowBudget()
        if "budget" in ov and isinstance(ov["budget"], dict):
            for k, v in ov["budget"].items():
                if hasattr(budget, k):
                    setattr(budget, k, v)

        thresholds = ReviewThresholds()
        if "thresholds" in ov and isinstance(ov["thresholds"], dict):
            for k, v in ov["thresholds"].items():
                if hasattr(thresholds, k):
                    setattr(thresholds, k, v)

        if ov.get("cheap_first"):
            ctx.setdefault("model_policy", "cheap_first")
        if ov.get("model"):
            ctx.setdefault("requested_model", ov["model"])

        if not re_execute:
            child_id = workflow_id
            self._store.register_branch(
                root_id=root_id,
                parent_id=workflow_id,
                child_id=child_id,
                kind=BranchKind.FORK,
                fork_from_event_index=fork_from_event_index,
                overrides=overrides,
            )
            return child_id

        child_id = await self._runtime.submit(
            goal=goal,
            creator_id=run.creator_id,
            tenant_id=run.tenant_id,
            context=ctx,
            budget=budget,
            thresholds=thresholds,
            workflow_template=ctx.get("workflow_template"),
        )
        self._store.register_branch(
            root_id=root_id,
            parent_id=workflow_id,
            child_id=child_id,
            kind=BranchKind.FORK,
            fork_from_event_index=fork_from_event_index,
            overrides=overrides,
        )
        return child_id

    def compare(self, workflow_id: UUID, other_workflow_id: UUID) -> dict[str, Any]:
        snap_a = self._store.latest_snapshot(workflow_id)
        snap_b = self._store.latest_snapshot(other_workflow_id)
        if not snap_a or not snap_b:
            raise ValueError("Snapshots required for both workflows")
        diff = self._store.compare_snapshots(snap_a.id, snap_b.id)
        return {
            "base_workflow_id": str(workflow_id),
            "compare_workflow_id": str(other_workflow_id),
            "diff": diff.to_dict(),
        }

    def versions(self, workflow_id: UUID) -> list[dict[str, Any]]:
        return self._store.list_versions(workflow_id)

    def lineage(self, workflow_id: UUID) -> list[dict[str, Any]]:
        run = self._runtime.get_run(workflow_id)
        root = workflow_id
        if run and run.context.get("root_workflow_id"):
            try:
                root = UUID(str(run.context["root_workflow_id"]))
            except ValueError:
                root = workflow_id
        return self._store.branch_lineage(root)

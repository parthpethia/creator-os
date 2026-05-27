"""Sprint 10: In-process workflow snapshots, versions, branches, and diffs.

Persists replay artifacts alongside the autonomous runtime (DB migration 00016
for production persistence). Keeps orchestration core unchanged.
"""
from __future__ import annotations

import difflib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4


class BranchKind(str, Enum):
    ORIGINAL = "original"
    FORK = "fork"
    REPLAY = "replay"


@dataclass
class WorkflowSnapshot:
    id: UUID
    workflow_run_id: UUID
    goal: str
    state: str
    context: dict[str, Any]
    final_output: dict[str, Any] | None
    events: list[dict[str, Any]]
    messages: list[dict[str, Any]]
    budget: dict[str, Any]
    thresholds: dict[str, Any]
    lineage: dict[str, Any] = field(default_factory=dict)
    captured_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    version_number: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "workflow_run_id": str(self.workflow_run_id),
            "goal": self.goal,
            "state": self.state,
            "context": self.context,
            "final_output": self.final_output,
            "events": self.events,
            "messages": self.messages,
            "budget": self.budget,
            "thresholds": self.thresholds,
            "lineage": self.lineage,
            "captured_at": self.captured_at.isoformat(),
            "version_number": self.version_number,
        }


@dataclass
class WorkflowBranch:
    id: UUID
    root_workflow_run_id: UUID
    parent_workflow_run_id: UUID | None
    child_workflow_run_id: UUID
    branch_kind: BranchKind
    fork_from_event_index: int | None = None
    overrides: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class ExecutionDiff:
    id: UUID
    base_snapshot_id: UUID
    compare_snapshot_id: UUID
    diff_summary: dict[str, Any]
    event_diff: dict[str, Any]
    output_diff: dict[str, Any]
    cost_delta_usd: float
    quality_delta: float | None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "base_snapshot_id": str(self.base_snapshot_id),
            "compare_snapshot_id": str(self.compare_snapshot_id),
            "diff_summary": self.diff_summary,
            "event_diff": self.event_diff,
            "output_diff": self.output_diff,
            "cost_delta_usd": self.cost_delta_usd,
            "quality_delta": self.quality_delta,
            "created_at": self.created_at.isoformat(),
        }


class WorkflowExecutionStore:
    """Stores snapshots and branch lineage for replay/fork/compare."""

    def __init__(self) -> None:
        self._snapshots: dict[UUID, WorkflowSnapshot] = {}
        self._by_run: dict[UUID, list[UUID]] = {}
        self._versions: dict[UUID, int] = {}
        self._branches: list[WorkflowBranch] = []
        self._diffs: dict[UUID, ExecutionDiff] = {}

    def capture_from_run(self, run: Any) -> WorkflowSnapshot:
        """Build snapshot from AutonomousRun."""
        from app.agents.orchestration.review_loop import ReviewThresholds

        version = self._versions.get(run.id, 0) + 1
        self._versions[run.id] = version

        thresholds = run.thresholds
        if isinstance(thresholds, ReviewThresholds):
            thresh_dict = {
                "approve_min": thresholds.approve_min,
                "revise_min": thresholds.revise_min,
                "reject_below": thresholds.reject_below,
                "max_revisions": thresholds.max_revisions,
            }
        else:
            thresh_dict = {}

        snap = WorkflowSnapshot(
            id=uuid4(),
            workflow_run_id=run.id,
            goal=run.goal,
            state=run.state.value if hasattr(run.state, "value") else str(run.state),
            context=dict(run.context),
            final_output=run.final_output,
            events=[e.to_dict() for e in run.events],
            messages=[
                {
                    "id": str(m.id),
                    "from_agent": m.from_agent,
                    "to_agent": m.to_agent,
                    "type": m.message_type.value,
                    "payload": m.payload,
                    "created_at": m.created_at.isoformat(),
                }
                for m in run.bus.history(limit=500)
            ],
            budget={
                "max_revisions": run.budget.max_revisions,
                "revisions_used": run.budget.revisions_used,
                "max_tool_calls": run.budget.max_tool_calls,
                "tool_calls_used": run.budget.tool_calls_used,
                "max_tokens": run.budget.max_tokens,
                "tokens_used": run.budget.tokens_used,
                "max_cost_usd": run.budget.max_cost_usd,
                "cost_used": run.budget.cost_used,
            },
            thresholds=thresh_dict,
            lineage={
                "parent_workflow_id": str(run.context.get("parent_workflow_id"))
                if run.context.get("parent_workflow_id")
                else None,
                "root_workflow_id": str(run.context.get("root_workflow_id") or run.id),
                "fork_from_event_index": run.context.get("fork_from_event_index"),
                "overrides": run.context.get("fork_overrides", {}),
            },
            version_number=version,
        )
        self._snapshots[snap.id] = snap
        self._by_run.setdefault(run.id, []).append(snap.id)
        return snap

    def get_snapshot(self, snapshot_id: UUID) -> WorkflowSnapshot | None:
        return self._snapshots.get(snapshot_id)

    def latest_snapshot(self, workflow_run_id: UUID) -> WorkflowSnapshot | None:
        ids = self._by_run.get(workflow_run_id, [])
        if not ids:
            return None
        return self._snapshots[ids[-1]]

    def list_versions(self, workflow_run_id: UUID) -> list[dict[str, Any]]:
        ids = self._by_run.get(workflow_run_id, [])
        return [self._snapshots[sid].to_dict() for sid in ids if sid in self._snapshots]

    def register_branch(
        self,
        *,
        root_id: UUID,
        parent_id: UUID | None,
        child_id: UUID,
        kind: BranchKind,
        fork_from_event_index: int | None = None,
        overrides: dict[str, Any] | None = None,
    ) -> WorkflowBranch:
        branch = WorkflowBranch(
            id=uuid4(),
            root_workflow_run_id=root_id,
            parent_workflow_run_id=parent_id,
            child_workflow_run_id=child_id,
            branch_kind=kind,
            fork_from_event_index=fork_from_event_index,
            overrides=overrides or {},
        )
        self._branches.append(branch)
        return branch

    def branch_lineage(self, root_id: UUID) -> list[dict[str, Any]]:
        return [
            {
                "id": str(b.id),
                "root_workflow_run_id": str(b.root_workflow_run_id),
                "parent_workflow_run_id": str(b.parent_workflow_run_id) if b.parent_workflow_run_id else None,
                "child_workflow_run_id": str(b.child_workflow_run_id),
                "branch_kind": b.branch_kind.value,
                "fork_from_event_index": b.fork_from_event_index,
                "overrides": b.overrides,
                "created_at": b.created_at.isoformat(),
            }
            for b in self._branches
            if b.root_workflow_run_id == root_id or b.child_workflow_run_id == root_id
        ]

    def compare_snapshots(self, base_id: UUID, compare_id: UUID) -> ExecutionDiff:
        base = self._snapshots[base_id]
        other = self._snapshots[compare_id]

        base_events = [e.get("event_type") for e in base.events]
        other_events = [e.get("event_type") for e in other.events]
        event_diff = {
            "base_count": len(base_events),
            "compare_count": len(other_events),
            "added_event_types": sorted(set(other_events) - set(base_events)),
            "removed_event_types": sorted(set(base_events) - set(other_events)),
            "timeline_diff": list(
                difflib.unified_diff(
                    [json.dumps(e, default=str)[:120] for e in base.events[:50]],
                    [json.dumps(e, default=str)[:120] for e in other.events[:50]],
                    lineterm="",
                )
            )[:40],
        }

        base_out = json.dumps(base.final_output or {}, sort_keys=True, default=str)
        other_out = json.dumps(other.final_output or {}, sort_keys=True, default=str)
        output_diff = {
            "changed": base_out != other_out,
            "unified_diff": list(
                difflib.unified_diff(
                    base_out.splitlines(),
                    other_out.splitlines(),
                    lineterm="",
                )
            )[:60],
        }

        cost_delta = float(other.budget.get("cost_used", 0)) - float(base.budget.get("cost_used", 0))
        base_score = _extract_score(base.final_output)
        other_score = _extract_score(other.final_output)
        quality_delta = (other_score - base_score) if base_score is not None and other_score is not None else None

        diff = ExecutionDiff(
            id=uuid4(),
            base_snapshot_id=base_id,
            compare_snapshot_id=compare_id,
            diff_summary={
                "base_state": base.state,
                "compare_state": other.state,
                "base_revisions": base.budget.get("revisions_used"),
                "compare_revisions": other.budget.get("revisions_used"),
            },
            event_diff=event_diff,
            output_diff=output_diff,
            cost_delta_usd=cost_delta,
            quality_delta=quality_delta,
        )
        self._diffs[diff.id] = diff
        return diff

    def get_diff(self, diff_id: UUID) -> ExecutionDiff | None:
        return self._diffs.get(diff_id)

    def replay_payload(self, workflow_run_id: UUID) -> dict[str, Any] | None:
        snap = self.latest_snapshot(workflow_run_id)
        if not snap:
            return None
        return {
            "mode": "replay",
            "snapshot": snap.to_dict(),
            "task_graph": _events_to_task_graph(snap.events),
            "replayable": True,
        }


def _extract_score(final_output: dict[str, Any] | None) -> float | None:
    if not final_output:
        return None
    review = final_output.get("review") or {}
    if isinstance(review, dict) and "overall_score" in review:
        try:
            return float(review["overall_score"])
        except (TypeError, ValueError):
            pass
    eng = final_output.get("engagement") or {}
    if isinstance(eng, dict) and "engagement_score" in eng:
        try:
            return float(eng["engagement_score"])
        except (TypeError, ValueError):
            pass
    return None


def _events_to_task_graph(events: list[dict[str, Any]]) -> dict[str, Any]:
    nodes: list[dict[str, Any]] = []
    for e in events:
        if e.get("event_type") == "agent_started":
            data = e.get("data") or {}
            nodes.append(
                {
                    "name": data.get("step") or data.get("agent_id"),
                    "agent_type": data.get("agent_id"),
                    "started": e.get("timestamp"),
                }
            )
        if e.get("event_type") == "agent_completed":
            data = e.get("data") or {}
            for n in nodes:
                if n.get("agent_type") == data.get("agent_id") and "completed" not in n:
                    n["completed"] = e.get("timestamp")
                    n["confidence"] = data.get("confidence")
    return {"nodes": nodes, "edge_order": [n.get("name") for n in nodes]}


@lru_cache
def get_execution_store() -> WorkflowExecutionStore:
    return WorkflowExecutionStore()

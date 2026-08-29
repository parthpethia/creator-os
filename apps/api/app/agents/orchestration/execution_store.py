"""Sprint 10: Workflow snapshots, versions, branches, and diffs with Supabase persistence.

Persists replay artifacts alongside the autonomous runtime using database migration 00016
tables (workflow_snapshots, workflow_versions, workflow_branches, execution_diffs)
with in-memory fallback.
"""
from __future__ import annotations

import difflib
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

from app.repos.supabase_client import SupabaseRepoClient, RepositoryError

logger = logging.getLogger(__name__)

SYSTEM_USER_ID = UUID("00000000-0000-0000-0000-000000000000")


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
    """Stores snapshots and branch lineage for replay/fork/compare with Supabase persistence."""

    def __init__(self, client: SupabaseRepoClient | None = None) -> None:
        self._db: SupabaseRepoClient | None = client
        self._db_initialized = False
        self._snapshots: dict[UUID, WorkflowSnapshot] = {}
        self._by_run: dict[UUID, list[UUID]] = {}
        self._versions: dict[UUID, int] = {}
        self._branches: list[WorkflowBranch] = []
        self._diffs: dict[UUID, ExecutionDiff] = {}

    @property
    def db(self) -> SupabaseRepoClient | None:
        if not self._db_initialized:
            self._db_initialized = True
            if self._db is None:
                try:
                    self._db = SupabaseRepoClient.from_settings()
                except Exception as exc:
                    logger.debug("Supabase client unavailable for execution_store: %s", exc)
                    self._db = None
        return self._db

    def _ensure_user(self, user_id: UUID | None) -> UUID:
        uid = user_id or SYSTEM_USER_ID
        client = self.db
        if client:
            try:
                client.ensure_user_row(uid)
            except Exception:
                pass
        return uid

    def capture_from_run(self, run: Any) -> WorkflowSnapshot:
        """Build snapshot from AutonomousRun and persist to Supabase."""
        from app.agents.orchestration.review_loop import ReviewThresholds

        version = self._versions.get(run.id, 0) + 1
        self._versions[run.id] = version

        thresholds = getattr(run, "thresholds", None)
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

        # Persist snapshot to Supabase
        client = self.db
        if client:
            try:
                creator_id = getattr(run, "creator_id", None)
                user_id = self._ensure_user(creator_id)
                # First version row
                version_id = uuid4()
                client.client.table("workflow_versions").upsert({
                    "id": str(version_id),
                    "workflow_run_id": str(run.id),
                    "user_id": str(user_id),
                    "version_number": version,
                    "snapshot_id": str(snap.id),
                }, on_conflict="workflow_run_id,version_number").execute()

                # Snapshot row
                client.client.table("workflow_snapshots").insert({
                    "id": str(snap.id),
                    "workflow_run_id": str(run.id),
                    "user_id": str(user_id),
                    "version_id": str(version_id),
                    "goal": snap.goal,
                    "state": snap.state,
                    "context": snap.context,
                    "final_output": snap.final_output,
                    "events": snap.events,
                    "messages": snap.messages,
                    "budget": snap.budget,
                    "thresholds": snap.thresholds,
                    "lineage": snap.lineage,
                    "captured_at": snap.captured_at.isoformat(),
                }).execute()
            except Exception as exc:
                logger.warning("Failed to persist snapshot %s to Supabase: %s", snap.id, exc)

        return snap

    def get_snapshot(self, snapshot_id: UUID) -> WorkflowSnapshot | None:
        if snapshot_id in self._snapshots:
            return self._snapshots[snapshot_id]

        client = self.db
        if client:
            try:
                res = client.client.table("workflow_snapshots").select("*").eq("id", str(snapshot_id)).execute()
                if res.data:
                    row = res.data[0]
                    snap = WorkflowSnapshot(
                        id=UUID(row["id"]),
                        workflow_run_id=UUID(row["workflow_run_id"]),
                        goal=row["goal"],
                        state=row["state"],
                        context=row.get("context", {}),
                        final_output=row.get("final_output"),
                        events=row.get("events", []),
                        messages=row.get("messages", []),
                        budget=row.get("budget", {}),
                        thresholds=row.get("thresholds", {}),
                        lineage=row.get("lineage", {}),
                        captured_at=datetime.fromisoformat(row["captured_at"]),
                    )
                    self._snapshots[snap.id] = snap
                    return snap
            except Exception as exc:
                logger.warning("Failed to fetch snapshot %s from Supabase: %s", snapshot_id, exc)
        return None

    def latest_snapshot(self, workflow_run_id: UUID) -> WorkflowSnapshot | None:
        ids = self._by_run.get(workflow_run_id, [])
        if ids:
            return self._snapshots[ids[-1]]

        client = self.db
        if client:
            try:
                res = (
                    client.client.table("workflow_snapshots")
                    .select("*")
                    .eq("workflow_run_id", str(workflow_run_id))
                    .order("captured_at", desc=True)
                    .limit(1)
                    .execute()
                )
                if res.data:
                    row = res.data[0]
                    snap = WorkflowSnapshot(
                        id=UUID(row["id"]),
                        workflow_run_id=UUID(row["workflow_run_id"]),
                        goal=row["goal"],
                        state=row["state"],
                        context=row.get("context", {}),
                        final_output=row.get("final_output"),
                        events=row.get("events", []),
                        messages=row.get("messages", []),
                        budget=row.get("budget", {}),
                        thresholds=row.get("thresholds", {}),
                        lineage=row.get("lineage", {}),
                        captured_at=datetime.fromisoformat(row["captured_at"]),
                    )
                    self._snapshots[snap.id] = snap
                    self._by_run.setdefault(workflow_run_id, []).append(snap.id)
                    return snap
            except Exception as exc:
                logger.warning("Failed to fetch latest snapshot for %s from Supabase: %s", workflow_run_id, exc)

        return None

    def list_versions(self, workflow_run_id: UUID) -> list[dict[str, Any]]:
        ids = self._by_run.get(workflow_run_id, [])
        if ids:
            return [self._snapshots[sid].to_dict() for sid in ids if sid in self._snapshots]

        client = self.db
        if client:
            try:
                res = (
                    client.client.table("workflow_snapshots")
                    .select("*")
                    .eq("workflow_run_id", str(workflow_run_id))
                    .order("captured_at", desc=False)
                    .execute()
                )
                if res.data:
                    return [
                        {
                            "id": row["id"],
                            "workflow_run_id": row["workflow_run_id"],
                            "goal": row["goal"],
                            "state": row["state"],
                            "context": row.get("context", {}),
                            "final_output": row.get("final_output"),
                            "events": row.get("events", []),
                            "messages": row.get("messages", []),
                            "budget": row.get("budget", {}),
                            "thresholds": row.get("thresholds", {}),
                            "lineage": row.get("lineage", {}),
                            "captured_at": row["captured_at"],
                            "version_number": idx + 1,
                        }
                        for idx, row in enumerate(res.data)
                    ]
            except Exception as exc:
                logger.warning("Failed to list snapshot versions for %s from Supabase: %s", workflow_run_id, exc)

        return []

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

        client = self.db
        if client:
            try:
                user_id = self._ensure_user(None)
                client.client.table("workflow_branches").insert({
                    "id": str(branch.id),
                    "root_workflow_run_id": str(root_id),
                    "parent_workflow_run_id": str(parent_id) if parent_id else None,
                    "child_workflow_run_id": str(child_id),
                    "user_id": str(user_id),
                    "branch_kind": kind.value,
                    "fork_from_event_index": fork_from_event_index,
                    "overrides": overrides or {},
                }).execute()
            except Exception as exc:
                logger.warning("Failed to register branch %s in Supabase: %s", branch.id, exc)

        return branch

    def branch_lineage(self, root_id: UUID) -> list[dict[str, Any]]:
        local = [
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
        if local:
            return local

        client = self.db
        if client:
            try:
                res = (
                    client.client.table("workflow_branches")
                    .select("*")
                    .or_(f"root_workflow_run_id.eq.{root_id},child_workflow_run_id.eq.{root_id}")
                    .execute()
                )
                if res.data:
                    return res.data
            except Exception as exc:
                logger.warning("Failed to fetch branch lineage for %s from Supabase: %s", root_id, exc)

        return []

    def compare_snapshots(self, base_id: UUID, compare_id: UUID) -> ExecutionDiff:
        base = self.get_snapshot(base_id)
        other = self.get_snapshot(compare_id)
        if not base or not other:
            raise ValueError("Snapshots not found for comparison")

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

        client = self.db
        if client:
            try:
                user_id = self._ensure_user(None)
                client.client.table("execution_diffs").insert({
                    "id": str(diff.id),
                    "base_snapshot_id": str(base_id),
                    "compare_snapshot_id": str(compare_id),
                    "user_id": str(user_id),
                    "diff_summary": diff.diff_summary,
                    "event_diff": diff.event_diff,
                    "output_diff": diff.output_diff,
                    "cost_delta_usd": diff.cost_delta_usd,
                    "quality_delta": diff.quality_delta,
                }).execute()
            except Exception as exc:
                logger.warning("Failed to persist execution diff %s to Supabase: %s", diff.id, exc)

        return diff

    def get_diff(self, diff_id: UUID) -> ExecutionDiff | None:
        if diff_id in self._diffs:
            return self._diffs[diff_id]

        client = self.db
        if client:
            try:
                res = client.client.table("execution_diffs").select("*").eq("id", str(diff_id)).execute()
                if res.data:
                    row = res.data[0]
                    diff = ExecutionDiff(
                        id=UUID(row["id"]),
                        base_snapshot_id=UUID(row["base_snapshot_id"]),
                        compare_snapshot_id=UUID(row["compare_snapshot_id"]),
                        diff_summary=row.get("diff_summary", {}),
                        event_diff=row.get("event_diff", {}),
                        output_diff=row.get("output_diff", {}),
                        cost_delta_usd=float(row.get("cost_delta_usd", 0)),
                        quality_delta=float(row["quality_delta"]) if row.get("quality_delta") is not None else None,
                    )
                    self._diffs[diff.id] = diff
                    return diff
            except Exception as exc:
                logger.warning("Failed to fetch execution diff %s from Supabase: %s", diff_id, exc)

        return None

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

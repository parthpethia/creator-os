"""Repository for workflow_runs, agent_tasks, and execution_traces tables.

Provides Supabase-backed persistence for the orchestration engine with graceful error handling.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from app.repos.supabase_client import SupabaseRepoClient, RepositoryError

import os
import json

logger = logging.getLogger(__name__)

SYSTEM_USER_ID = UUID("00000000-0000-0000-0000-000000000000")

_STORE_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".runtime_orchestration_store.json")


def _read_disk_store() -> dict[str, Any]:
    if os.path.exists(_STORE_FILE):
        try:
            with open(_STORE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"runs": {}, "tasks": {}, "traces": {}}


def _write_disk_store(store: dict[str, Any]) -> None:
    try:
        with open(_STORE_FILE, "w", encoding="utf-8") as f:
            json.dump(store, f, indent=2)
    except Exception:
        pass


class OrchestrationRepository:
    """CRUD operations for orchestration database tables with persistent fallback storage."""

    _fallback_runs: dict[str, dict[str, Any]] = {}
    _fallback_tasks: dict[str, list[dict[str, Any]]] = {}
    _fallback_traces: dict[str, list[dict[str, Any]]] = {}

    def __init__(self, client: SupabaseRepoClient | None = None) -> None:
        self._db: SupabaseRepoClient | None = client
        self._db_initialized = False

    @property
    def db(self) -> SupabaseRepoClient | None:
        if not self._db_initialized:
            self._db_initialized = True
            if self._db is None:
                try:
                    self._db = SupabaseRepoClient.from_settings()
                except Exception as exc:
                    logger.debug("Supabase repository client unavailable for orchestration: %s", exc)
                    self._db = None
        return self._db

    def _ensure_user(self, user_id: UUID) -> UUID:
        client = self.db
        if not client:
            return user_id
        try:
            client.ensure_user_row(user_id)
            return user_id
        except Exception as exc:
            logger.debug("Failed to ensure user row for %s: %s", user_id, exc)
            return user_id

    async def upsert_workflow_run(
        self,
        *,
        workflow_id: UUID,
        goal: str,
        creator_id: UUID | None = None,
        state: str = "pending",
        context: dict[str, Any] | None = None,
        task_graph: dict[str, Any] | None = None,
        outputs: dict[str, Any] | None = None,
        error_message: str | None = None,
        started_at: datetime | None = None,
        completed_at: datetime | None = None,
    ) -> dict[str, Any] | None:
        user_id = creator_id or SYSTEM_USER_ID
        payload = {
            "id": str(workflow_id),
            "user_id": str(user_id),
            "goal": goal,
            "state": state.lower(),
            "context": context or {},
            "task_graph": task_graph or {},
            "outputs": outputs or {},
            "error_message": error_message,
            "started_at": started_at.isoformat() if started_at else None,
            "completed_at": completed_at.isoformat() if completed_at else None,
        }
        # Always store in fallback repository buffer & disk store
        OrchestrationRepository._fallback_runs[str(workflow_id)] = payload
        store = _read_disk_store()
        store.setdefault("runs", {})[str(workflow_id)] = payload
        _write_disk_store(store)

        client = self.db
        if client:
            try:
                ensure_id = self._ensure_user(user_id)
                payload["user_id"] = str(ensure_id)
                response = (
                    client.client.table("workflow_runs")
                    .upsert(payload, on_conflict="id")
                    .execute()
                )
                if response.data:
                    return response.data[0]
            except Exception as exc:
                logger.debug("Failed to upsert workflow run %s to Supabase: %s", workflow_id, exc)

        return payload

    async def get_workflow_run(self, workflow_id: UUID) -> dict[str, Any] | None:
        client = self.db
        if client:
            try:
                response = (
                    client.client.table("workflow_runs")
                    .select("*")
                    .eq("id", str(workflow_id))
                    .execute()
                )
                if response.data:
                    return response.data[0]
            except Exception as exc:
                logger.debug("Failed to fetch workflow run %s from Supabase: %s", workflow_id, exc)

        run = OrchestrationRepository._fallback_runs.get(str(workflow_id))
        if not run:
            store = _read_disk_store()
            run = store.get("runs", {}).get(str(workflow_id))
        return run

    async def list_workflow_runs(self, limit: int = 50, user_id: UUID | None = None) -> list[dict[str, Any]]:
        client = self.db
        if client:
            try:
                query = (
                    client.client.table("workflow_runs")
                    .select("*")
                    .order("created_at", desc=True)
                    .limit(limit)
                )
                if user_id:
                    query = query.eq("user_id", str(user_id))
                response = query.execute()
                if response.data:
                    return response.data
            except Exception as exc:
                logger.debug("Failed to list workflow runs from Supabase: %s", exc)

        store = _read_disk_store()
        all_runs = {**store.get("runs", {}), **OrchestrationRepository._fallback_runs}
        runs = list(all_runs.values())
        if user_id:
            runs = [r for r in runs if r.get("user_id") == str(user_id)]
        return runs[:limit]

    async def save_agent_tasks(
        self,
        workflow_id: UUID,
        tasks: list[dict[str, Any]],
        creator_id: UUID | None = None,
    ) -> None:
        if not tasks:
            return

        user_id = creator_id or SYSTEM_USER_ID
        payloads = []
        for task in tasks:
            payloads.append({
                "id": str(task.get("id") or uuid4()),
                "workflow_run_id": str(workflow_id),
                "user_id": str(user_id),
                "name": task.get("name", "task"),
                "agent_type": task.get("agent_type", "unknown"),
                "state": (task.get("state") or "pending").lower(),
                "priority": task.get("priority", 0),
                "input_data": task.get("input_data", {}),
                "result": task.get("result"),
                "dependencies": [str(d) for d in task.get("dependencies", [])],
                "retries": task.get("retries", 0),
                "max_retries": task.get("max_retries", 3),
                "timeout_seconds": task.get("timeout_seconds", 300),
                "error_message": task.get("error_message"),
                "started_at": task.get("started_at"),
                "completed_at": task.get("completed_at"),
            })

        # Save to fallback storage & disk store
        existing_tasks = OrchestrationRepository._fallback_tasks.setdefault(str(workflow_id), [])
        task_map = {t["id"]: t for t in existing_tasks}
        for p in payloads:
            task_map[p["id"]] = p
        store = _read_disk_store()
        tasks_disk = store.setdefault("tasks", {}).get(str(workflow_id), [])
        disk_task_map = {t["id"]: t for t in tasks_disk}
        for p in payloads:
            disk_task_map[p["id"]] = p
        store["tasks"][str(workflow_id)] = list(disk_task_map.values())
        _write_disk_store(store)

        client = self.db
        if client:
            try:
                ensure_id = self._ensure_user(user_id)
                for p in payloads:
                    p["user_id"] = str(ensure_id)
                client.client.table("agent_tasks").upsert(payloads, on_conflict="id").execute()
            except Exception as exc:
                logger.debug("Failed to upsert agent tasks for workflow %s: %s", workflow_id, exc)

    async def get_agent_tasks(self, workflow_id: UUID) -> list[dict[str, Any]]:
        client = self.db
        if client:
            try:
                response = (
                    client.client.table("agent_tasks")
                    .select("*")
                    .eq("workflow_run_id", str(workflow_id))
                    .execute()
                )
                if response.data:
                    return response.data
            except Exception as exc:
                logger.debug("Failed to fetch agent tasks for %s: %s", workflow_id, exc)

        tasks = OrchestrationRepository._fallback_tasks.get(str(workflow_id))
        if not tasks:
            store = _read_disk_store()
            tasks = store.get("tasks", {}).get(str(workflow_id), [])
        return tasks

    async def save_execution_trace(
        self,
        *,
        workflow_id: UUID,
        event_type: str,
        data: dict[str, Any],
        agent_id: str | None = None,
        task_id: UUID | None = None,
        creator_id: UUID | None = None,
    ) -> None:
        user_id = creator_id or SYSTEM_USER_ID
        payload = {
            "workflow_run_id": str(workflow_id),
            "user_id": str(user_id),
            "trace_id": str(uuid4()),
            "event_type": event_type,
            "agent_id": agent_id,
            "task_id": str(task_id) if task_id else None,
            "data": data,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # Save to fallback storage
        OrchestrationRepository._fallback_traces.setdefault(str(workflow_id), []).append(payload)

        client = self.db
        if client:
            try:
                ensure_id = self._ensure_user(user_id)
                payload["user_id"] = str(ensure_id)
                client.client.table("execution_traces").insert(payload).execute()
            except Exception as exc:
                logger.debug("Failed to record execution trace for workflow %s: %s", workflow_id, exc)

    async def get_execution_traces(self, workflow_id: UUID, limit: int = 200) -> list[dict[str, Any]]:
        client = self.db
        if client:
            try:
                response = (
                    client.client.table("execution_traces")
                    .select("*")
                    .eq("workflow_run_id", str(workflow_id))
                    .order("timestamp", desc=False)
                    .limit(limit)
                    .execute()
                )
                if response.data:
                    return response.data
            except Exception as exc:
                logger.debug("Failed to fetch execution traces for %s: %s", workflow_id, exc)

        return OrchestrationRepository._fallback_traces.get(str(workflow_id), [])[:limit]

    async def get_workflow_run_hydrated(self, workflow_id: UUID) -> dict[str, Any] | None:
        """Fetch full workflow run with agent tasks and execution trace events for DB state hydration."""
        run_data = await self.get_workflow_run(workflow_id)
        if not run_data:
            return None

        tasks = await self.get_agent_tasks(workflow_id)
        events = await self.get_execution_traces(workflow_id)

        run_data["tasks"] = tasks
        run_data["events"] = events
        return run_data

    async def save_workflow_events(
        self,
        workflow_id: UUID,
        events: list[dict[str, Any]],
        creator_id: UUID | None = None,
    ) -> None:
        """Bulk append workflow events to execution_traces table."""
        for ev in events:
            await self.save_execution_trace(
                workflow_id=workflow_id,
                event_type=ev.get("event_type", "workflow_event"),
                data=ev.get("data", ev.get("details", {})),
                agent_id=ev.get("agent_id"),
                task_id=UUID(ev["task_id"]) if ev.get("task_id") and isinstance(ev.get("task_id"), str) else None,
                creator_id=creator_id,
            )

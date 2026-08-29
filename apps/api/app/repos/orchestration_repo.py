"""Repository for workflow_runs, agent_tasks, and execution_traces tables.

Provides Supabase-backed persistence for the orchestration engine with graceful error handling.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from app.repos.supabase_client import SupabaseRepoClient, RepositoryError

logger = logging.getLogger(__name__)

SYSTEM_USER_ID = UUID("00000000-0000-0000-0000-000000000000")


class OrchestrationRepository:
    """CRUD operations for orchestration database tables."""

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
        client = self.db
        if not client:
            return None

        user_id = self._ensure_user(creator_id or SYSTEM_USER_ID)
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

        try:
            response = (
                client.client.table("workflow_runs")
                .upsert(payload, on_conflict="id")
                .execute()
            )
            if response.data:
                return response.data[0]
        except Exception as exc:
            logger.warning("Failed to upsert workflow run %s: %s", workflow_id, exc)
        return None

    async def get_workflow_run(self, workflow_id: UUID) -> dict[str, Any] | None:
        client = self.db
        if not client:
            return None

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
            logger.warning("Failed to fetch workflow run %s: %s", workflow_id, exc)
        return None

    async def list_workflow_runs(self, limit: int = 50, user_id: UUID | None = None) -> list[dict[str, Any]]:
        client = self.db
        if not client:
            return []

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
            return response.data or []
        except Exception as exc:
            logger.warning("Failed to list workflow runs: %s", exc)
            return []

    async def save_agent_tasks(
        self,
        workflow_id: UUID,
        tasks: list[dict[str, Any]],
        creator_id: UUID | None = None,
    ) -> None:
        client = self.db
        if not client or not tasks:
            return

        user_id = self._ensure_user(creator_id or SYSTEM_USER_ID)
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

        try:
            client.client.table("agent_tasks").upsert(payloads, on_conflict="id").execute()
        except Exception as exc:
            logger.warning("Failed to upsert agent tasks for workflow %s: %s", workflow_id, exc)

    async def get_agent_tasks(self, workflow_id: UUID) -> list[dict[str, Any]]:
        client = self.db
        if not client:
            return []

        try:
            response = (
                client.client.table("agent_tasks")
                .select("*")
                .eq("workflow_run_id", str(workflow_id))
                .execute()
            )
            return response.data or []
        except Exception as exc:
            logger.warning("Failed to fetch agent tasks for %s: %s", workflow_id, exc)
            return []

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
        client = self.db
        if not client:
            return

        user_id = self._ensure_user(creator_id or SYSTEM_USER_ID)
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

        try:
            client.client.table("execution_traces").insert(payload).execute()
        except Exception as exc:
            logger.debug("Failed to record execution trace for workflow %s: %s", workflow_id, exc)

    async def get_execution_traces(self, workflow_id: UUID, limit: int = 200) -> list[dict[str, Any]]:
        client = self.db
        if not client:
            return []

        try:
            response = (
                client.client.table("execution_traces")
                .select("*")
                .eq("workflow_run_id", str(workflow_id))
                .order("timestamp", desc=False)
                .limit(limit)
                .execute()
            )
            return response.data or []
        except Exception as exc:
            logger.warning("Failed to fetch execution traces for %s: %s", workflow_id, exc)
            return []

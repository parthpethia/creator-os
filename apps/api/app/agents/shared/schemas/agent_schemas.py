from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class ExecuteGoalRequest(BaseModel):
    goal: str
    context: dict[str, Any] = {}
    creator_id: UUID | None = None
    workflow_template: str | None = None
    platform: str | None = None


class ExecuteGoalResponse(BaseModel):
    workflow_id: UUID
    status: str
    message: str = "Workflow submitted successfully"


class WorkflowStatusResponse(BaseModel):
    id: UUID
    goal: str
    creator_id: UUID | None
    state: str
    started_at: datetime | None
    completed_at: datetime | None
    task_count: int
    completed_tasks: int
    failed_tasks: int


class WorkflowDetailResponse(BaseModel):
    id: UUID
    goal: str
    creator_id: UUID | None
    state: str
    started_at: datetime | None
    completed_at: datetime | None
    task_count: int
    completed_tasks: int
    failed_tasks: int
    tasks: dict[str, Any] = {}
    events: list[dict[str, Any]] = []


class RetryRequest(BaseModel):
    pass


class RetryResponse(BaseModel):
    success: bool
    message: str


class TraceEvent(BaseModel):
    workflow_id: str
    event_type: str
    data: dict[str, Any]
    timestamp: str


class TraceResponse(BaseModel):
    workflow_id: UUID
    events: list[TraceEvent]
    total_count: int

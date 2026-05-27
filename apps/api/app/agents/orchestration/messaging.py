"""Sprint 9: Inter-agent messaging primitives.

Agents communicate within a workflow through structured messages on a shared
`WorkflowBus`. Messages are persisted on the workflow run for observability
and replay.
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class MessageType(str, Enum):
    HANDOFF = "handoff"
    REQUEST_REVIEW = "request_review"
    REVIEW_RESULT = "review_result"
    REVISION_REQUEST = "revision_request"
    REVISION_RESULT = "revision_result"
    ESCALATION = "escalation"
    CONFIDENCE_SIGNAL = "confidence_signal"
    APPROVAL_REQUEST = "approval_request"
    APPROVAL_DECISION = "approval_decision"
    SYSTEM = "system"


class AgentMessage(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    workflow_run_id: UUID
    from_agent: str
    to_agent: str
    message_type: MessageType
    payload: dict[str, Any] = Field(default_factory=dict)
    correlation_id: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def short_summary(self) -> str:
        keys = list(self.payload.keys())[:5]
        return f"{self.message_type.value} {self.from_agent}->{self.to_agent} keys={keys}"


class WorkflowBus:
    """In-memory message bus scoped to a workflow run."""

    def __init__(self, workflow_run_id: UUID) -> None:
        self.workflow_run_id = workflow_run_id
        self._messages: list[AgentMessage] = []
        self._subscribers: list[Any] = []

    def post(
        self,
        *,
        from_agent: str,
        to_agent: str,
        message_type: MessageType,
        payload: dict[str, Any] | None = None,
        correlation_id: str | None = None,
    ) -> AgentMessage:
        msg = AgentMessage(
            workflow_run_id=self.workflow_run_id,
            from_agent=from_agent,
            to_agent=to_agent,
            message_type=message_type,
            payload=payload or {},
            correlation_id=correlation_id,
        )
        self._messages.append(msg)
        for sub in list(self._subscribers):
            try:
                sub(msg)
            except Exception:
                continue
        return msg

    def history(self, limit: int = 200) -> list[AgentMessage]:
        return self._messages[-limit:]

    def subscribe(self, callback) -> None:
        self._subscribers.append(callback)

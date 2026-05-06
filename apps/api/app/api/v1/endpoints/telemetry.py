"""Authenticated, async telemetry endpoint.

Production-safe constraints:
  - Auth-gated: requires valid JWT via ``get_current_user_id``.
  - Async: DB write pushed to ``BackgroundTasks`` — returns 202 immediately.
  - Expendable: if the background task fails, data is silently lost.
    This is acceptable — telemetry must never degrade user experience.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends

from app.core.dependencies import get_current_user_id
from app.schemas.telemetry import TelemetryPayload
from app.services.factory import usage_logs_repo

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


@router.post("", status_code=202)
async def ingest_event(
    payload: TelemetryPayload,
    background_tasks: BackgroundTasks,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> dict[str, str]:
    """Fire-and-forget telemetry ingestion.

    Returns ``202 Accepted`` immediately.  The actual database write
    happens in a background task and its failure is silently ignored
    (the ``UsageLogsRepository.log_action`` method already swallows
    exceptions internally).
    """
    background_tasks.add_task(
        usage_logs_repo.log_action,
        user_id=user_id,
        action=payload.event.value,
        resource_type="telemetry",
        metadata=payload.context if payload.context else None,
    )
    return {"status": "accepted"}

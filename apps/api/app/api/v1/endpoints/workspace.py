import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import get_current_user_id
from app.repos.supabase_client import RepositoryError
from app.schemas.workspace import WorkspaceStateOut, WorkspaceStateUpdateIn
from app.services.factory import workspace_repo

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/workspace", tags=["workspace"])


@router.get("/state", response_model=WorkspaceStateOut)
async def get_workspace_state(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> WorkspaceStateOut:
    """Get the canonical workspace state for the current creator."""
    try:
        return await workspace_repo.get_by_user_id(user_id=user_id)
    except Exception as exc:
        logger.error("Failed to retrieve workspace state for user %s: %s", user_id, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to load workspace state.",
        ) from exc


@router.patch("/state", response_model=WorkspaceStateOut)
async def update_workspace_state(
    payload: WorkspaceStateUpdateIn,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> WorkspaceStateOut:
    """Update canonical workspace state (e.g. onboarding steps, DNA completion)."""
    try:
        return await workspace_repo.update_state(user_id=user_id, updates=payload)
    except Exception as exc:
        logger.error("Failed to update workspace state for user %s: %s", user_id, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update workspace state.",
        ) from exc

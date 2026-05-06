import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status

from app.core.dependencies import get_current_user_id
from app.repos.supabase_client import RepositoryError
from app.schemas.scripts import (
    ScriptGenerateRequest,
    ScriptGenerateResponse,
    ScriptLatestResponse,
    ScriptSaveDraftRequest,
    ScriptSaveDraftResponse,
    ScriptUploadRequest,
    ScriptUploadResponse,
    ScriptPublishRequest,
)
from app.services.factory import scripts_service, usage_logs_repo

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/scripts", tags=["scripts"])


@router.post("/upload", response_model=ScriptUploadResponse)
async def upload_scripts(
    payload: ScriptUploadRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> ScriptUploadResponse:
    try:
        uploaded = await scripts_service.upload_scripts(user_id=user_id, items=payload.scripts)
        return ScriptUploadResponse(uploaded_count=len(uploaded), scripts=uploaded)
    except RepositoryError as exc:
        logger.error(f"[Scripts Endpoint] Upload repository failure: {str(exc)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Upload failed due to a database issue. Please try again.",
        ) from exc
    except Exception as exc:
        logger.error(f"[Scripts Endpoint] Upload unexpected failure: {type(exc).__name__} - {str(exc)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Upload failed due to an unexpected error. Please try again.",
        ) from exc


@router.post("/generate", response_model=ScriptGenerateResponse)
async def generate_script(
    payload: ScriptGenerateRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    background_tasks: BackgroundTasks,
) -> ScriptGenerateResponse:
    try:
        script = await scripts_service.generate_script(user_id=user_id, request=payload)
        return ScriptGenerateResponse(script=script)
    except Exception as exc:
        # Log generation failure asynchronously — NO prompt/script content,
        # only the exception class name.  Telemetry is expendable.
        background_tasks.add_task(
            usage_logs_repo.log_action,
            user_id=user_id,
            action="generation_failure",
            resource_type="script",
            metadata={"error_type": type(exc).__name__},
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Script generation failed. Please try again.",
        ) from exc


@router.get("/latest", response_model=ScriptLatestResponse)
async def latest_script(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> ScriptLatestResponse:
    try:
        script = await scripts_service.get_latest_script(user_id=user_id)
        return ScriptLatestResponse(script=script)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Script continuity is temporarily unavailable",
        ) from exc


@router.post("/save-draft", response_model=ScriptSaveDraftResponse)
async def save_draft(
    payload: ScriptSaveDraftRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> ScriptSaveDraftResponse:
    try:
        script = await scripts_service.save_draft(user_id=user_id, script=payload.script)
        return ScriptSaveDraftResponse(script=script)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to save draft right now",
        ) from exc


@router.patch("/{script_id}/publish", response_model=ScriptSaveDraftResponse)
async def publish_script(
    script_id: UUID,
    payload: ScriptPublishRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> ScriptSaveDraftResponse:
    try:
        script = await scripts_service.publish_script(user_id=user_id, script_id=script_id)
        return ScriptSaveDraftResponse(script=script)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to publish script right now",
        ) from exc

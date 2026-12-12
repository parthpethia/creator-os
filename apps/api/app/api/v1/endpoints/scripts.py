import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, status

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
    GeneratedScriptOut,
    SectionRewriteRequest,
    SectionRewriteResponse,
    ScriptAuditResponse,
    ScriptUpdateRequest,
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
    except HTTPException:
        raise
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
    x_idempotency_key: str | None = Header(None, alias="X-Idempotency-Key"),
) -> ScriptGenerateResponse:
    from app.core.idempotency import (
        check_and_store_idempotency_key,
        get_idempotency_result,
        store_idempotency_result,
    )

    idem_key = payload.idempotency_key or x_idempotency_key
    endpoint = "script_generate"

    if idem_key:
        cached = get_idempotency_result(idem_key, endpoint=endpoint)
        if cached:
            return ScriptGenerateResponse(**cached)
        if not check_and_store_idempotency_key(idem_key, endpoint=endpoint):
            cached = get_idempotency_result(idem_key, endpoint=endpoint)
            if cached:
                return ScriptGenerateResponse(**cached)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Script generation is already underway for this request.",
            )

    try:
        script = await scripts_service.generate_script(user_id=user_id, request=payload)
        resp = ScriptGenerateResponse(script=script)

        if idem_key:
            import json
            resp_dict = json.loads(resp.model_dump_json())
            store_idempotency_result(idem_key, resp_dict, endpoint=endpoint)

        return resp
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"[Scripts Endpoint] generate_script failed: {exc}", exc_info=True)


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


@router.patch("/{script_id}/publish")
async def publish_script(
    script_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    payload: ScriptPublishRequest | None = None,
    x_idempotency_key: str | None = Header(None, alias="X-Idempotency-Key"),
):

    from app.services.publishing_service import PublishingService

    idem_key = getattr(payload, "idempotency_key", None) or x_idempotency_key
    pub_service = PublishingService()

    try:
        receipt = await pub_service.publish(
            user_id=user_id,
            script_id=script_id,
            platform="youtube",
            idempotency_key=idem_key,
        )
        updated_script = await scripts_service.publish_script(user_id=user_id, script_id=script_id)
        return {
            "status": "published",
            "script": updated_script,
            "receipt": receipt,
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Failed to publish script %s: %s", script_id, exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to publish script right now",
        ) from exc


@router.get("/receipts/{receipt_id}")
async def get_publication_receipt(
    receipt_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
):
    """Retrieve a publication receipt by ID with strict tenant ownership enforcement."""
    from app.services.publishing_service import PublishingService

    pub_service = PublishingService()
    receipt = await pub_service.get_receipt(user_id=user_id, receipt_id=receipt_id)
    if not receipt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Publication receipt {receipt_id} not found.",
        )
    return receipt


@router.post("/section/rewrite", response_model=SectionRewriteResponse)
async def rewrite_section(
    payload: SectionRewriteRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> SectionRewriteResponse:
    return await scripts_service.rewrite_section(user_id=user_id, req=payload)


@router.post("/{script_id}/audit", response_model=ScriptAuditResponse)
async def audit_script(
    script_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> ScriptAuditResponse:
    return await scripts_service.audit_script(user_id=user_id, script_id=script_id)


@router.get("/{script_id}", response_model=GeneratedScriptOut)
async def get_script(
    script_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> GeneratedScriptOut:
    return await scripts_service.get_by_id(user_id=user_id, script_id=script_id)


@router.patch("/{script_id}", response_model=GeneratedScriptOut)
async def update_script(
    script_id: UUID,
    payload: ScriptUpdateRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> GeneratedScriptOut:
    return await scripts_service.update_script(user_id=user_id, script_id=script_id, req=payload)


@router.get("", response_model=list[GeneratedScriptOut])
async def list_scripts(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    status: str | None = None,
) -> list[GeneratedScriptOut]:
    """List all generated and draft scripts for authenticated user."""
    return await scripts_service.list_by_user(user_id=user_id, status=status)



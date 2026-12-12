import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status

from app.core.dependencies import get_current_user_id
from app.repos.supabase_client import RepositoryError
from app.schemas.content_sources import (
    ContentSourceIngestResponse,
    ContentSourceOut,
    YouTubeIngestRequest,
)
from app.services.factory import content_ingestion_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ingest", tags=["ingestion"])


@router.post("/file", response_model=ContentSourceIngestResponse)
async def ingest_file(
    file: UploadFile = File(...),
    user_id: Annotated[UUID, Depends(get_current_user_id)] = None,  # type: ignore[assignment]
) -> ContentSourceIngestResponse:
    """Upload and parse a TXT, PDF, or DOCX document through the unified ingestion pipeline."""
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File name is missing.")

    filename_lower = file.filename.lower()
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(file_bytes) > content_ingestion_service.MAX_FILE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Uploaded file exceeds maximum allowed size of {content_ingestion_service.MAX_FILE_BYTES // (1024 * 1024)}MB.",
        )

    if filename_lower.endswith(".pdf") or file.content_type == "application/pdf":
        source_type = "pdf"
        raw_text = content_ingestion_service.extract_text_from_pdf(file_bytes)
    elif filename_lower.endswith(".docx") or "wordprocessingml" in (file.content_type or ""):
        source_type = "docx"
        raw_text = content_ingestion_service.extract_text_from_docx(file_bytes)
    elif filename_lower.endswith(".txt") or (file.content_type and "text" in file.content_type):
        source_type = "txt"
        raw_text = file_bytes.decode("utf-8", errors="replace").strip()
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported format. Please upload .txt, .pdf, or .docx files.",
        )

    try:
        return await content_ingestion_service.ingest_source(
            user_id=user_id,
            source_type=source_type,
            title=file.filename,
            raw_content=raw_text,
            original_filename=file.filename,
        )
    except RepositoryError as exc:
        logger.error("Database failure during file ingestion: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database write failed while saving uploaded content. Please try again.",
        ) from exc


@router.post("/youtube", response_model=ContentSourceIngestResponse)
async def ingest_youtube(
    payload: YouTubeIngestRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> ContentSourceIngestResponse:
    """Extract and ingest transcript from YouTube video or Shorts URL."""
    try:
        return await content_ingestion_service.ingest_youtube(
            user_id=user_id,
            url=payload.url,
            title_override=payload.title,
            content_format_hint=payload.content_format_hint,
            pov_hint=payload.pov_hint,
        )
    except RepositoryError as exc:
        logger.error("Database failure during YouTube ingestion: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database write failed while saving YouTube transcript. Please try again.",
        ) from exc


@router.post("/sources/{source_id}/retry", response_model=ContentSourceIngestResponse)
async def retry_source(
    source_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> ContentSourceIngestResponse:
    """Retry a failed content source (e.g., transient YouTube failure) without duplicating records."""
    try:
        return await content_ingestion_service.retry_source(user_id=user_id, source_id=source_id)
    except RepositoryError as exc:
        logger.error("Database failure during source retry: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database failure while retrying content ingestion.",
        ) from exc


@router.get("/sources", response_model=list[ContentSourceOut])
async def list_sources(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> list[ContentSourceOut]:
    """List ingested content sources for the authenticated user (paginated)."""
    try:
        return await content_ingestion_service.sources_repo.list_by_user(
            user_id=user_id,
            limit=limit,
            offset=offset,
        )
    except RepositoryError as exc:
        logger.error("Database failure listing sources: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to load uploaded sources right now.",
        ) from exc

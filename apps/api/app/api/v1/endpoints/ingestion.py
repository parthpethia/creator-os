import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.core.dependencies import get_current_user_id
from app.schemas.content_sources import (
    ContentSourceOut,
    ContentSourceIngestResponse,
    YouTubeIngestRequest,
)
from app.services.content_ingestion_service import ContentIngestionService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ingest", tags=["ingestion"])
ingestion_service = ContentIngestionService()


@router.post("/file", response_model=ContentSourceIngestResponse)
async def ingest_file(
    file: UploadFile = File(...),
    user_id: Annotated[UUID, Depends(get_current_user_id)] = None,
) -> ContentSourceIngestResponse:
    """Upload and parse a TXT, PDF, or DOCX document with deduplication."""
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File name is missing.")

    filename_lower = file.filename.lower()
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")

    source_type = "txt"
    if filename_lower.endswith(".pdf") or file.content_type == "application/pdf":
        source_type = "pdf"
        raw_text = ingestion_service.extract_text_from_pdf(file_bytes)
    elif filename_lower.endswith(".docx") or "wordprocessingml" in (file.content_type or ""):
        source_type = "docx"
        raw_text = ingestion_service.extract_text_from_docx(file_bytes)
    elif filename_lower.endswith(".txt") or (file.content_type and "text" in file.content_type):
        source_type = "txt"
        raw_text = file_bytes.decode("utf-8", errors="replace").strip()
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported format. Please upload .txt, .pdf, or .docx files.",
        )

    return await ingestion_service.ingest_source(
        user_id=user_id,
        source_type=source_type,
        title=file.filename,
        raw_content=raw_text,
    )


@router.post("/youtube", response_model=ContentSourceIngestResponse)
async def ingest_youtube(
    payload: YouTubeIngestRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> ContentSourceIngestResponse:
    """Extract and ingest transcript from YouTube video URL."""
    title, transcript_text = await ingestion_service.fetch_youtube_transcript(payload.url)
    display_title = payload.title or title

    return await ingestion_service.ingest_source(
        user_id=user_id,
        source_type="youtube_video",
        title=display_title,
        raw_content=transcript_text,
        source_url=payload.url,
    )


@router.get("/sources", response_model=list[ContentSourceOut])
async def list_sources(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> list[ContentSourceOut]:
    """List all ingested content sources for the authenticated user."""
    return await ingestion_service.sources_repo.list_by_user(user_id=user_id)

from __future__ import annotations

import io
import re
import hashlib
import logging
from uuid import UUID, uuid4
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse

from fastapi import HTTPException, status

from app.repos.content_sources_repo import ContentSourcesRepository
from app.repos.scripts_repo import ScriptsRepository
from app.repos.workspace_repo import WorkspaceRepository
from app.schemas.content_sources import ContentSourceOut, ContentSourceIngestResponse
from app.schemas.scripts import UploadedScriptOut
from app.schemas.workspace import WorkspaceStateUpdateIn

logger = logging.getLogger(__name__)


class ContentIngestionService:
    def __init__(
        self,
        content_sources_repo: ContentSourcesRepository | None = None,
        scripts_repo: ScriptsRepository | None = None,
        workspace_repo: WorkspaceRepository | None = None,
    ) -> None:
        self.sources_repo = content_sources_repo or ContentSourcesRepository()
        self.scripts_repo = scripts_repo or ScriptsRepository()
        self.workspace_repo = workspace_repo or WorkspaceRepository()

    @staticmethod
    def extract_text_from_pdf(file_bytes: bytes) -> str:
        """Extract plain text from PDF bytes."""
        try:
            import pypdf
            reader = pypdf.PdfReader(io.BytesIO(file_bytes))
            pages = []
            for i, page in enumerate(reader.pages):
                text = page.extract_text()
                if text:
                    pages.append(text.strip())
            extracted = "\n\n".join(pages).strip()
            if not extracted:
                raise ValueError("PDF contains no readable text or is an image-only scan.")
            return extracted
        except Exception as exc:
            logger.warning("PDF extraction failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Could not extract text from PDF: {exc}",
            ) from exc

    @staticmethod
    def extract_text_from_docx(file_bytes: bytes) -> str:
        """Extract plain text from DOCX bytes."""
        try:
            import docx
            doc = docx.Document(io.BytesIO(file_bytes))
            paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            extracted = "\n\n".join(paragraphs).strip()
            if not extracted:
                raise ValueError("DOCX contains no readable text.")
            return extracted
        except Exception as exc:
            logger.warning("DOCX extraction failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Could not extract text from DOCX: {exc}",
            ) from exc

    @staticmethod
    def extract_youtube_video_id(url_or_id: str) -> str:
        """Extract standard YouTube 11-char video ID from various YouTube URL formats."""
        cleaned = url_or_id.strip()
        if re.match(r"^[a-zA-Z0-9_-]{11}$", cleaned):
            return cleaned

        parsed = urlparse(cleaned)
        if "youtu.be" in parsed.netloc:
            return parsed.path.strip("/")
        if "youtube.com" in parsed.netloc:
            if "/shorts/" in parsed.path:
                return parsed.path.split("/shorts/")[1].split("/")[0]
            query = parse_qs(parsed.query)
            if "v" in query:
                return query["v"][0]

        match = re.search(r"(?:v=|\/)([a-zA-Z0-9_-]{11})", cleaned)
        if match:
            return match.group(1)

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid YouTube URL format. Provide a valid video or shorts link.",
        )

    async def fetch_youtube_transcript(self, url: str) -> tuple[str, str]:
        """Fetch verbatim transcript segments for a YouTube video."""
        video_id = self.extract_youtube_video_id(url)
        try:
            from youtube_transcript_api import YouTubeTranscriptApi
            transcript_list = YouTubeTranscriptApi.get_transcript(video_id)
            lines = [entry["text"].strip() for entry in transcript_list if entry.get("text")]
            full_transcript = " ".join(lines).strip()
            if not full_transcript:
                raise ValueError("YouTube video has empty transcript.")
            title = f"YouTube Video ({video_id})"
            return title, full_transcript
        except Exception as exc:
            logger.warning("YouTube transcript fetch failed for video_id=%s: %s", video_id, exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Could not retrieve transcript from YouTube video: {exc}. Ensure the video has closed captions enabled.",
            ) from exc

    async def ingest_source(
        self,
        user_id: UUID,
        source_type: str,
        title: str,
        raw_content: str,
        source_url: str | None = None,
    ) -> ContentSourceIngestResponse:
        """Ingest and deduplicate content, store in content_sources and uploaded_scripts, update workspace state."""
        clean_text = raw_content.strip()
        if not clean_text:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot ingest empty content.",
            )

        # Compute deterministic SHA-256 hash for deduplication
        content_hash = hashlib.sha256(clean_text.encode("utf-8")).hexdigest()

        # Check existing deduplication
        existing = await self.sources_repo.get_by_hash(user_id=user_id, content_hash=content_hash)
        if existing:
            return ContentSourceIngestResponse(
                source=existing,
                deduplicated=True,
                message=f"Content '{title}' already ingested.",
            )

        # Store in content_sources
        new_source = ContentSourceOut(
            id=uuid4(),
            user_id=user_id,
            source_type=source_type,
            source_url=source_url,
            title=title,
            raw_content=clean_text,
            content_hash=content_hash,
            status="ready",
            created_at=datetime.now(timezone.utc),
            processed_at=datetime.now(timezone.utc),
        )
        saved_source = await self.sources_repo.create(new_source)

        # Mirror into uploaded_scripts for legacy DNA & voice retrieval compatibility
        uploaded_script = UploadedScriptOut(
            id=saved_source.id,
            user_id=user_id,
            source_type="file" if source_type in ("txt", "pdf", "docx") else "paste",
            file_name=title,
            file_type=source_type,
            storage_path=source_url,
            raw_text=clean_text,
            processing_status="ready",
            script_word_count=len(clean_text.split()),
        )
        await self.scripts_repo.create_many(user_id=user_id, scripts=[uploaded_script])

        # Canonical server workspace state update
        await self.workspace_repo.update_state(
            user_id=user_id,
            updates=WorkspaceStateUpdateIn(
                corpus_ready=True,
                onboarding_status="content_uploaded",
            ),
        )

        return ContentSourceIngestResponse(
            source=saved_source,
            deduplicated=False,
            message="Content source successfully ingested and processed.",
        )

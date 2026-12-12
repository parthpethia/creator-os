"""Unified Content Ingestion Pipeline.

Single backend entry point for paste, TXT, PDF, DOCX, and YouTube links.
Preserves raw_text untouched, maintains normalized_text + SHA-256 deduplication,
separates source registry (content_sources) from analyzable content (uploaded_scripts),
runs automatic ContentUnderstanding + VoiceIngest, and updates workspace_state.
"""

from __future__ import annotations

import hashlib
import io
import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException, status

from app.repos.content_sources_repo import ContentSourcesRepository
from app.repos.scripts_repo import ScriptsRepository
from app.repos.supabase_client import RepositoryError
from app.repos.workspace_repo import WorkspaceRepository
from app.schemas.content_sources import ContentSourceIngestResponse, ContentSourceOut
from app.schemas.scripts import ScriptUploadItemIn, UploadedScriptOut
from app.schemas.workspace import WorkspaceStateUpdateIn
from app.services.content_understanding_service import (
    ContentUnderstandingService,
    normalize_content_text,
)
from app.services.youtube_service import (
    YouTubeIngestionError,
    extract_youtube_content,
    parse_youtube_url,
)

logger = logging.getLogger(__name__)


class ContentIngestionService:
    MAX_BATCH_SIZE = 50
    MAX_TEXT_LENGTH = 100_000
    MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB
    MAX_RETRIES = 3

    def __init__(
        self,
        content_sources_repo: ContentSourcesRepository | None = None,
        scripts_repo: ScriptsRepository | None = None,
        workspace_repo: WorkspaceRepository | None = None,
        understanding_service: ContentUnderstandingService | None = None,
        voice_ingest_service: Any | None = None,
    ) -> None:
        self.sources_repo = content_sources_repo or ContentSourcesRepository()
        self.scripts_repo = scripts_repo or ScriptsRepository()
        self.workspace_repo = workspace_repo or WorkspaceRepository()
        self.understanding_service = understanding_service or ContentUnderstandingService()
        self.voice_ingest_service = voice_ingest_service

    # ------------------------------------------------------------------
    # Extractors
    # ------------------------------------------------------------------

    @staticmethod
    def extract_text_from_pdf(file_bytes: bytes) -> str:
        try:
            import pypdf

            reader = pypdf.PdfReader(io.BytesIO(file_bytes))
            pages = [page.extract_text().strip() for page in reader.pages if page.extract_text()]
            extracted = "\n\n".join(p for p in pages if p).strip()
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
        """Backward-compatible video ID helper delegating to youtube_service."""
        try:
            return parse_youtube_url(url_or_id).video_id
        except YouTubeIngestionError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    async def fetch_youtube_transcript(self, url: str) -> tuple[str, str]:
        """Backward-compatible wrapper returning (title, raw_text)."""
        try:
            res = await extract_youtube_content(url)
            return res.title or f"YouTube Video ({res.video_id})", res.raw_text
        except YouTubeIngestionError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    # ------------------------------------------------------------------
    # Unified ingestion core
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_text(raw_text: str) -> tuple[str, str, str]:
        if not raw_text or not raw_text.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot ingest empty content.",
            )
        if len(raw_text) > ContentIngestionService.MAX_TEXT_LENGTH:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Script text exceeds maximum length of {ContentIngestionService.MAX_TEXT_LENGTH} characters.",
            )
        normalized = normalize_content_text(raw_text)
        if not normalized:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot ingest empty content.",
            )
        content_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        return raw_text, normalized, content_hash

    async def _advance_workspace_after_content(self, user_id: UUID) -> None:
        current = await self.workspace_repo.get_by_user_id(user_id)
        next_status = current.onboarding_status
        if next_status in ("not_started", "empty", "profile_created", "content_uploaded", "content_processing"):
            next_status = "content_ready"
        await self.workspace_repo.update_state(
            user_id=user_id,
            updates=WorkspaceStateUpdateIn(
                corpus_ready=True,
                onboarding_status=next_status,
                last_processed_at=datetime.now(timezone.utc),
                last_error=None,
            ),
        )

    async def _run_understanding_and_voice(
        self,
        *,
        user_id: UUID,
        script: UploadedScriptOut,
        url_format: str | None = None,
    ) -> UploadedScriptOut:
        """Automatically classify, segment, analyze, and trigger voice ingestion."""
        analysis = await self.understanding_service.analyze_content(
            raw_text=script.raw_text or "",
            source_type=script.source_type,
            url_format=url_format,
            duration_seconds=script.duration_seconds,
            language=script.language,
            title=script.title or script.file_name,
            transcript_segments=script.transcript_segments,
            use_llm=True,
        )

        understanding_json = analysis["understanding_json"]
        sections = understanding_json.get("sections", [])

        # Voice ingestion is automatic; embedding unavailability never invalidates content.
        voice_status = "skipped"
        if self.voice_ingest_service is not None:
            try:
                voice_res = await self.voice_ingest_service.ingest_content_item(
                    user_id=user_id,
                    content_id=script.id,
                    raw_text=script.raw_text or "",
                    source_type=script.source_type,
                    content_format=analysis["content_format"],
                    language=script.language,
                    sections=sections,
                    source_label=script.title or script.file_name,
                )
                voice_status = "ingested" if voice_res.chunk_count > 0 else "already_ingested"
            except Exception as exc:
                logger.warning("Automatic voice ingestion failed for content %s (non-fatal): %s", script.id, exc)
                voice_status = f"failed: {type(exc).__name__}"

        understanding_json["voice_ingest_status"] = voice_status

        updated_script = await self.scripts_repo.update_understanding(
            user_id=user_id,
            content_id=script.id,
            updates={
                "normalized_text": analysis["normalized_text"],
                "content_format": analysis["content_format"],
                "content_type": analysis["content_type"],
                "pov_type": analysis["pov_type"],
                "understanding_json": understanding_json,
                "processing_version": analysis["processing_version"],
                "processing_status": "ready",
            },
        )
        return updated_script

    async def ingest_source(
        self,
        *,
        user_id: UUID,
        source_type: str,
        title: str,
        raw_content: str,
        source_url: str | None = None,
        original_filename: str | None = None,
        external_source_id: str | None = None,
        canonical_url: str | None = None,
        url_format: str | None = None,
        duration_seconds: int | None = None,
        language: str | None = None,
        transcript_segments: list[dict[str, Any]] | None = None,
        metadata_json: dict[str, Any] | None = None,
        existing_source_id: UUID | None = None,
    ) -> ContentSourceIngestResponse:
        """Unified ingestion entrypoint for text, file, and YouTube inputs."""
        raw_text, normalized_text, content_hash = self._validate_text(raw_content)
        clean_title = (title or "").strip() or original_filename or "Untitled Content"

        # 1. Deduplication check
        existing = await self.sources_repo.get_by_hash(user_id=user_id, content_hash=content_hash)
        if existing and (existing_source_id is None or existing.id != existing_source_id):
            if existing.processing_status != "completed" and existing.content_id:
                existing_script = await self.scripts_repo.get_by_id(user_id=user_id, script_id=existing.content_id)
                if existing_script:
                    updated_script = await self._run_understanding_and_voice(
                        user_id=user_id, script=existing_script, url_format=existing.url_format
                    )
                    existing = await self.sources_repo.update_source(
                        user_id=user_id,
                        source_id=existing.id,
                        updates={
                            "status": "ready",
                            "processing_status": "completed",
                            "extraction_status": "completed",
                            "metadata_json": {
                                **(existing.metadata_json or {}),
                                "content_format": updated_script.content_format,
                                "content_type": updated_script.content_type,
                                "pov_type": updated_script.pov_type,
                                "duration_seconds": updated_script.duration_seconds,
                                "language": updated_script.language,
                            },
                        },
                    )
            return ContentSourceIngestResponse(
                source=existing,
                deduplicated=True,
                message=f"Content '{clean_title}' already ingested.",
            )

        existing_script_by_hash = await self.scripts_repo.get_by_hash(user_id=user_id, content_hash=content_hash)
        if existing_script_by_hash and existing_source_id is None:
            # Backfill source registry if a legacy uploaded_scripts row existed without content_sources
            source_obj = ContentSourceOut(
                id=uuid4(),
                user_id=user_id,
                source_type=source_type,
                source_url=source_url,
                original_filename=original_filename,
                external_source_id=external_source_id,
                canonical_url=canonical_url,
                url_format=url_format,
                title=clean_title,
                raw_content=raw_text,
                content_hash=content_hash,
                status="ready",
                extraction_status="completed",
                processing_status="completed",
                content_id=existing_script_by_hash.id,
                content_format=existing_script_by_hash.content_format,
                content_type=existing_script_by_hash.content_type,
                pov_type=existing_script_by_hash.pov_type,
                duration_seconds=existing_script_by_hash.duration_seconds,
                language=existing_script_by_hash.language,
                metadata_json={
                    **(metadata_json or {}),
                    "content_format": existing_script_by_hash.content_format,
                    "content_type": existing_script_by_hash.content_type,
                    "pov_type": existing_script_by_hash.pov_type,
                },
                processed_at=datetime.now(timezone.utc),
            )
            saved_source = await self.sources_repo.create(source_obj)
            return ContentSourceIngestResponse(
                source=saved_source,
                deduplicated=True,
                message=f"Content '{clean_title}' already ingested.",
            )

        now_dt = datetime.now(timezone.utc)
        source_id = existing_source_id or uuid4()
        content_id = uuid4()
        base_meta = dict(metadata_json or {})

        # 2. Persist source registry record
        if existing_source_id is None:
            new_source = ContentSourceOut(
                id=source_id,
                user_id=user_id,
                source_type=source_type,
                source_url=source_url,
                original_filename=original_filename,
                external_source_id=external_source_id,
                canonical_url=canonical_url,
                url_format=url_format,
                title=clean_title,
                raw_content=raw_text,
                content_hash=content_hash,
                status="processing",
                extraction_status="completed",
                processing_status="processing",
                retryable=True,
                content_id=content_id,
                metadata_json=base_meta,
                created_at=now_dt,
                processed_at=now_dt,
            )
            saved_source = await self.sources_repo.create(new_source)
            # If concurrent insert hit a duplicate hash, return deduplicated winner
            if saved_source.id != source_id:
                return ContentSourceIngestResponse(
                    source=saved_source,
                    deduplicated=True,
                    message=f"Content '{clean_title}' already ingested.",
                )
        else:
            saved_source = await self.sources_repo.update_source(
                user_id=user_id,
                source_id=existing_source_id,
                updates={
                    "title": clean_title,
                    "raw_content": raw_text,
                    "content_hash": content_hash,
                    "status": "processing",
                    "extraction_status": "completed",
                    "processing_status": "processing",
                    "last_error": None,
                    "error": None,
                    "content_id": content_id,
                    "metadata_json": base_meta,
                },
            )

        # 3. Persist canonical analyzable content record (preserving original raw_text!)
        script_record = UploadedScriptOut(
            id=content_id,
            user_id=user_id,
            source_id=saved_source.id,
            source_type=source_type,
            file_name=original_filename or clean_title,
            file_type=source_type,
            storage_path=source_url,
            raw_text=raw_text,
            normalized_text=normalized_text,
            content_hash=content_hash,
            title=clean_title,
            language=language,
            duration_seconds=duration_seconds,
            transcript_segments=transcript_segments,
            metadata_json=base_meta,
            processing_status="processing",
            script_word_count=len(normalized_text.split()),
        )
        created_list = await self.scripts_repo.create_many(user_id=user_id, scripts=[script_record])
        created_script = created_list[0]

        # 4. Run automatic understanding & voice ingestion
        try:
            understood_script = await self._run_understanding_and_voice(
                user_id=user_id,
                script=created_script,
                url_format=url_format,
            )
        except Exception as exc:
            err_msg = f"Content understanding failed: {exc}"
            logger.error(err_msg, exc_info=True)
            await self.sources_repo.update_source(
                user_id=user_id,
                source_id=saved_source.id,
                updates={
                    "status": "failed",
                    "processing_status": "failed",
                    "last_error": err_msg,
                    "error": err_msg,
                },
            )
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=err_msg) from exc

        # 5. Mark source completed with classification summary
        final_meta = {
            **base_meta,
            "content_format": understood_script.content_format,
            "content_type": understood_script.content_type,
            "pov_type": understood_script.pov_type,
            "duration_seconds": understood_script.duration_seconds,
            "language": understood_script.language,
        }
        final_source = await self.sources_repo.update_source(
            user_id=user_id,
            source_id=saved_source.id,
            updates={
                "status": "ready",
                "extraction_status": "completed",
                "processing_status": "completed",
                "processed_at": datetime.now(timezone.utc).isoformat(),
                "last_error": None,
                "error": None,
                "metadata_json": final_meta,
            },
        )

        # 6. Update workspace state
        await self._advance_workspace_after_content(user_id)

        return ContentSourceIngestResponse(
            source=final_source,
            deduplicated=False,
            message="Content source successfully ingested and analyzed.",
        )

    async def ingest_batch(
        self,
        *,
        user_id: UUID,
        items: list[ScriptUploadItemIn],
    ) -> list[UploadedScriptOut]:
        """Unified batch entrypoint used by /scripts/upload for paste and TXT scripts."""
        if not items:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one script is required.",
            )
        if len(items) > self.MAX_BATCH_SIZE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Maximum {self.MAX_BATCH_SIZE} scripts per upload.",
            )

        results: list[UploadedScriptOut] = []
        for idx, item in enumerate(items):
            raw_text = item.raw_text or ""
            is_txt = (item.file_type or "").lower() == "txt" or (item.file_name or "").lower().endswith(".txt")
            src_type = "txt" if (item.source_type == "file" or is_txt) else "paste"
            title = item.title or item.file_name or f"Pasted Script {idx + 1}"
            meta: dict[str, Any] = {}
            if item.content_format_hint:
                meta["user_format_hint"] = item.content_format_hint
            if item.pov_hint:
                meta["user_pov_hint"] = item.pov_hint

            resp = await self.ingest_source(
                user_id=user_id,
                source_type=src_type,
                title=title,
                raw_content=raw_text,
                original_filename=item.file_name,
                source_url=item.storage_path,
                metadata_json=meta,
            )
            if resp.source.content_id:
                script_row = await self.scripts_repo.get_by_id(user_id=user_id, script_id=resp.source.content_id)
                if script_row:
                    results.append(script_row)
                    continue
            # Fallback lookup by hash if needed
            by_hash = await self.scripts_repo.get_by_hash(user_id=user_id, content_hash=resp.source.content_hash)
            if by_hash:
                results.append(by_hash)

        return results

    async def ingest_youtube(
        self,
        *,
        user_id: UUID,
        url: str,
        title_override: str | None = None,
        content_format_hint: str | None = None,
        pov_hint: str | None = None,
        existing_source_id: UUID | None = None,
    ) -> ContentSourceIngestResponse:
        """Ingest a YouTube URL with transcript timestamps, metadata, and retryable error tracking."""
        parsed = parse_youtube_url(url)

        try:
            yt_res = await extract_youtube_content(url)
        except YouTubeIngestionError as exc:
            err_msg = exc.message
            if existing_source_id is not None:
                await self.sources_repo.update_source(
                    user_id=user_id,
                    source_id=existing_source_id,
                    updates={
                        "status": "failed",
                        "extraction_status": "failed",
                        "processing_status": "failed",
                        "retryable": exc.retryable,
                        "last_error": err_msg,
                        "error": err_msg,
                    },
                )
            else:
                failed_hash = f"failed:youtube:{parsed.video_id}"
                existing_failed = await self.sources_repo.get_by_hash(user_id=user_id, content_hash=failed_hash)
                if existing_failed:
                    await self.sources_repo.update_source(
                        user_id=user_id,
                        source_id=existing_failed.id,
                        updates={
                            "source_url": parsed.source_url,
                            "status": "failed",
                            "extraction_status": "failed",
                            "processing_status": "failed",
                            "retryable": exc.retryable,
                            "last_error": err_msg,
                            "error": err_msg,
                        },
                    )
                else:
                    await self.sources_repo.create(
                        ContentSourceOut(
                            id=uuid4(),
                            user_id=user_id,
                            source_type="youtube",
                            source_url=parsed.source_url,
                            external_source_id=parsed.video_id,
                            canonical_url=parsed.canonical_url,
                            url_format=parsed.url_format,
                            title=title_override or f"YouTube Video ({parsed.video_id})",
                            raw_content="",
                            content_hash=failed_hash,
                            status="failed",
                            extraction_status="failed",
                            processing_status="failed",
                            retry_count=0,
                            retryable=exc.retryable,
                            last_error=err_msg,
                            error=err_msg,
                            metadata_json={"url_format": parsed.url_format},
                        )
                    )
            try:
                await self.workspace_repo.update_state(
                    user_id=user_id,
                    updates=WorkspaceStateUpdateIn(last_error=err_msg),
                )
            except RepositoryError:
                pass
            raise HTTPException(status_code=exc.status_code, detail=err_msg) from exc

        meta: dict[str, Any] = {
            "video_id": yt_res.video_id,
            "canonical_url": yt_res.canonical_url,
            "url_format": yt_res.url_format,
            "author_name": yt_res.author_name,
            "is_generated_captions": yt_res.is_generated,
            "segment_count": len(yt_res.segments),
        }
        if content_format_hint:
            meta["user_format_hint"] = content_format_hint
        if pov_hint:
            meta["user_pov_hint"] = pov_hint

        display_title = (title_override or "").strip() or yt_res.title or f"YouTube Video ({yt_res.video_id})"

        return await self.ingest_source(
            user_id=user_id,
            source_type="youtube",
            title=display_title,
            raw_content=yt_res.raw_text,
            source_url=parsed.source_url,
            external_source_id=yt_res.video_id,
            canonical_url=yt_res.canonical_url,
            url_format=yt_res.url_format,
            duration_seconds=yt_res.duration_seconds,
            language=yt_res.language,
            transcript_segments=yt_res.segments,
            metadata_json=meta,
            existing_source_id=existing_source_id,
        )

    async def retry_source(self, *, user_id: UUID, source_id: UUID) -> ContentSourceIngestResponse:
        """Retry a failed ingestion source without duplicating records."""
        source = await self.sources_repo.get_by_id(user_id=user_id, source_id=source_id)
        if not source:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Content source not found.")

        if source.status == "ready" and source.processing_status == "completed":
            return ContentSourceIngestResponse(
                source=source,
                deduplicated=True,
                message="Content source already completed.",
            )

        if not source.retryable:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=source.last_error or "This source failed permanently and cannot be retried.",
            )

        if source.retry_count >= self.MAX_RETRIES:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Maximum retry limit ({self.MAX_RETRIES}) reached for this source.",
            )

        if source.source_type in ("youtube", "youtube_video"):
            target_url = source.source_url or source.canonical_url
            if not target_url:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot retry YouTube ingestion without a saved source URL.",
                )
            await self.sources_repo.update_source(
                user_id=user_id,
                source_id=source.id,
                updates={
                    "status": "retrying",
                    "extraction_status": "retrying",
                    "processing_status": "retrying",
                    "retry_count": source.retry_count + 1,
                },
            )
            return await self.ingest_youtube(
                user_id=user_id,
                url=target_url,
                title_override=source.title if not source.title.startswith("YouTube Video (") else None,
                existing_source_id=source.id,
            )

        # Retry understanding/processing for text/file sources that already have raw_content
        if source.raw_content:
            return await self.ingest_source(
                user_id=user_id,
                source_type=source.source_type,
                title=source.title,
                raw_content=source.raw_content,
                source_url=source.source_url,
                original_filename=source.original_filename,
                existing_source_id=source.id,
            )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot retry source because extracted text is missing; please re-upload.",
        )

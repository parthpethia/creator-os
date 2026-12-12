from typing import Any
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field


class TranscriptSegment(BaseModel):
    start: float = 0.0
    duration: float = 0.0
    text: str


class ContentSourceOut(BaseModel):
    id: UUID
    user_id: UUID
    source_type: str = Field(description="paste|txt|pdf|docx|youtube|youtube_video|youtube_channel|manual_script")
    source_url: str | None = None
    original_filename: str | None = None
    external_source_id: str | None = None
    canonical_url: str | None = None
    url_format: str | None = None
    title: str
    raw_content: str = ""
    content_hash: str
    status: str = "ready"  # pending|processing|ready|failed|retrying
    extraction_status: str = "completed"  # pending|processing|completed|failed|retrying
    processing_status: str = "pending"  # pending|processing|completed|failed|retrying
    retry_count: int = 0
    last_error: str | None = None
    retryable: bool = True
    content_id: UUID | None = None
    content_format: str = "unknown"  # short_form|long_form|mixed|unknown
    content_type: str = "unknown"  # reel|short|long_video|carousel|thread|article|podcast|script|unknown
    pov_type: str = "unknown"  # first_person|second_person|third_person|narrative|observational|mixed|unknown
    duration_seconds: int | None = None
    language: str | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    created_at: datetime | str | None = None
    processed_at: datetime | str | None = None


class ContentSourceIngestResponse(BaseModel):
    source: ContentSourceOut
    deduplicated: bool = False
    message: str = "Content ingested successfully."


class YouTubeIngestRequest(BaseModel):
    url: str
    title: str | None = None
    content_format_hint: str | None = None
    pov_hint: str | None = None

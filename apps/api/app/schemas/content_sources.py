from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field


class ContentSourceOut(BaseModel):
    id: UUID
    user_id: UUID
    source_type: str = Field(description="txt|pdf|docx|youtube_video|youtube_channel|manual_script")
    source_url: str | None = None
    title: str
    raw_content: str
    content_hash: str
    status: str = "ready"  # pending|processing|ready|failed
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

from uuid import UUID
from pydantic import BaseModel, Field
from datetime import datetime


class WorkspaceStateOut(BaseModel):
    user_id: UUID
    onboarding_status: str = Field(
        default="not_started",
        description="not_started|empty|profile_created|content_uploaded|content_processing|content_ready|dna_processing|dna_generated|ready|completed",
    )
    profile_complete: bool = False
    platform_connected: bool = False
    corpus_ready: bool = False
    dna_status: str = Field(default="pending", description="pending|processing|ready|failed")
    dna_version: int = 0
    first_ideas_generated: bool = False
    first_script_created: bool = False
    last_processed_at: datetime | str | None = None
    last_error: str | None = None
    preferred_content_style: str = "mixed"
    created_at: datetime | str | None = None
    updated_at: datetime | str | None = None


class WorkspaceStateUpdateIn(BaseModel):
    onboarding_status: str | None = None
    profile_complete: bool | None = None
    platform_connected: bool | None = None
    corpus_ready: bool | None = None
    dna_status: str | None = None
    dna_version: int | None = None
    first_ideas_generated: bool | None = None
    first_script_created: bool | None = None
    last_processed_at: datetime | str | None = None
    last_error: str | None = None
    preferred_content_style: str | None = None

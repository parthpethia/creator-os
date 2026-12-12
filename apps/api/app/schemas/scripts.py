from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import EntityBase


class ScriptUploadItemIn(BaseModel):
    source_type: str = Field(description="file or paste")
    file_name: str | None = None
    file_type: str | None = None
    raw_text: str | None = None
    storage_path: str | None = None
    title: str | None = None
    content_format_hint: str | None = None
    pov_hint: str | None = None


class ScriptUploadRequest(BaseModel):
    scripts: list[ScriptUploadItemIn]


class UploadedScriptOut(EntityBase):
    user_id: UUID
    source_id: UUID | None = None
    source_type: str
    file_name: str | None = None
    file_type: str | None = None
    storage_path: str | None = None
    raw_text: str | None = None
    normalized_text: str | None = None
    content_hash: str | None = None
    title: str | None = None
    language: str | None = None
    content_format: str = "unknown"
    content_type: str = "unknown"
    pov_type: str = "unknown"
    duration_seconds: int | None = None
    transcript_segments: list[dict[str, Any]] | None = None
    understanding_json: dict[str, Any] = Field(default_factory=dict)
    processing_version: str | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    processing_status: str = "ready"
    script_word_count: int = 0


class ScriptUploadResponse(BaseModel):
    uploaded_count: int
    scripts: list[UploadedScriptOut]


class ScriptGenerateRequest(BaseModel):
    idea_id: UUID
    selected_format: str = Field(description="short-form|long-form|carousel|thread")
    pov_instruction: str | None = None
    make_more_viral: bool = False
    make_more_authority_driven: bool = False
    # Sprint 4 Upgrade 6: per-request A/B override (None = use env default)
    use_voice_context: bool | None = None
    use_audience_context: bool | None = None
    use_performance_context: bool | None = None
    idempotency_key: str | None = None



class GeneratedScriptOut(EntityBase):
    user_id: UUID
    idea_id: UUID
    selected_format: str
    title: str
    hook: str
    body: str
    cta: str
    structure_json: dict[str, list[str]]
    creator_notes: list[str]
    voice_match_score: int
    tone_match_score: int
    hook_match_score: int
    strategic_alignment_score: int
    export_payload: dict[str, str]
    generation_status: str = "draft"
    generation_source: str = "mock"
    # Sprint 4: Visible voice intelligence metadata
    voice_confidence_used: int = 0
    prior_script_count: int = 0
    retrieved_chunk_count: int = 0
    dominant_tone_used: str = ""
    top_patterns_used: list[str] = Field(default_factory=list)
    # Upgrade 6: A/B tracking
    voice_context_enabled: bool = True
    # Upgrade 12: retrieval strength
    retrieval_strength: str = ""
    # Upgrade 13: disabled reason
    voice_disabled_reason: str = ""
    # Sprint 5: Audience resonance metadata
    audience_sophistication: str = ""
    audience_resonance_themes: list[str] = Field(default_factory=list)
    audience_cta_recommendation: str = ""
    audience_confidence: int = 0
    # Sprint 6: Performance Loop & Attribution
    is_published: bool = False
    published_at: datetime | None = None
    performance_confidence: int = 0
    best_performing_pattern_used: str = ""
    social_content_id: UUID | str | None = None
    publication_status: str | None = None
    external_url: str | None = None
    pov_instruction: str | None = None


class ScriptGenerateResponse(BaseModel):
    script: GeneratedScriptOut


class ScriptLatestResponse(BaseModel):
    script: GeneratedScriptOut | None = None


class ScriptSaveDraftRequest(BaseModel):
    script: GeneratedScriptOut


class ScriptSaveDraftResponse(BaseModel):
    script: GeneratedScriptOut


class ScriptPublishRequest(BaseModel):
    is_published: bool = True
    idempotency_key: str | None = None


class SectionRewriteRequest(BaseModel):
    section: str = Field(description="hook|body|cta|b_roll")
    current_text: str
    instruction: str
    idea_id: UUID | None = None


class SectionRewriteResponse(BaseModel):
    section: str
    rewritten_text: str
    alternatives: list[str] = Field(default_factory=list)
    explanation: str = ""


class ScriptAuditIssue(BaseModel):
    section: str
    issue: str
    severity: str = "medium"  # low|medium|high


class ScriptAuditRecommendation(BaseModel):
    id: str
    target_section: str
    actionable_fix: str
    proposed_text: str


class ScriptAuditResponse(BaseModel):
    overall_score: int
    hook_score: int
    retention_risk: str  # low|medium|high
    dna_fidelity: int
    clarity_score: int
    cta_score: int
    issues: list[ScriptAuditIssue] = Field(default_factory=list)
    recommendations: list[ScriptAuditRecommendation] = Field(default_factory=list)


class ScriptUpdateRequest(BaseModel):
    title: str | None = None
    hook: str | None = None
    body: str | None = None
    cta: str | None = None
    structure_json: dict[str, list[str]] | None = None



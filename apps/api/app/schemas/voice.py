"""Schemas for the Voice Clone ingestion pipeline (Sprint 3)."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import EntityBase


# ---------------------------------------------------------------------------
# Internal chunk model (not exposed via API)
# ---------------------------------------------------------------------------


class VoiceChunk(BaseModel):
    """A single structural chunk extracted from a creator script."""

    text: str
    chunk_type: str = Field(description="hook | body | cta | vocabulary")
    token_count: int = 0
    metadata: dict = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Embedded chunk (chunk + vector, ready for persistence)
# ---------------------------------------------------------------------------


class EmbeddedChunk(BaseModel):
    """A VoiceChunk paired with optional embedding vector."""

    text_chunk: str
    chunk_type: str
    source_type: str = "upload"
    content_id: UUID | None = None
    content_format: str = "unknown"
    language: str | None = None
    embedding_status: str = "unavailable"  # ready | unavailable | failed
    embedding_model: str | None = None
    processing_version: str = "v2"
    token_count: int = 0
    embedding: list[float] | None = None
    metadata: dict = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# API request / response
# ---------------------------------------------------------------------------


class VoiceIngestRequest(BaseModel):
    """Payload for POST /voice/ingest."""

    script_texts: list[str] = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Raw script / sample texts to ingest into brand voice.",
    )
    source_label: str | None = Field(
        default=None,
        description="Optional label for this batch (e.g. 'YouTube scripts Q1').",
    )


class VoiceIngestResponse(BaseModel):
    """Response from POST /voice/ingest — immediate product-visible feedback."""

    voice_id: UUID
    chunk_count: int
    token_count: int
    sample_count: int
    dominant_tone: str
    top_vocabulary_preview: list[str] = Field(
        default_factory=list,
        description="Top creator-specific words discovered.",
    )
    voice_confidence: int = Field(
        ge=0,
        le=100,
        description="Confidence score reflecting how well the voice is learned.",
    )


class BrandVoiceOut(EntityBase):
    """Full brand voice representation."""

    user_id: UUID
    name: str
    tone_map: dict = Field(default_factory=dict)
    vocabulary: list[str] = Field(default_factory=list)
    sentence_style: dict = Field(default_factory=dict)
    sample_count: int = 0
    is_default: bool = False


class VoiceProfileResponse(BaseModel):
    """Response from GET /voice/profile."""

    voice: BrandVoiceOut | None = None


# ---------------------------------------------------------------------------
# Sprint 4: Style pattern taxonomy + retrieval models
# ---------------------------------------------------------------------------


class StylePattern(str, Enum):
    """Closed taxonomy — 7 patterns, no free-text guessing."""

    QUESTION = "question"           # "Did you know...?" / "What if...?"
    CONTRARIAN = "contrarian"       # "Stop doing X" / "Nobody talks about..."
    LISTICLE = "listicle"           # "5 ways to..." / "3 mistakes..."
    STORY = "story"                 # "When I first..." / "Last year I..."
    COMMENT_CTA = "comment_cta"     # "Comment PLAN below"
    SAVE_CTA = "save_cta"          # "Save this for later"
    AUTHORITY_CTA = "authority_cta"  # "Follow for more strategy"


class RetrievedChunk(BaseModel):
    """A single chunk retrieved from voice embeddings."""

    text: str
    chunk_type: str
    similarity: float
    weight: float = 0.0
    detected_patterns: list[str] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)


class VoiceContext(BaseModel):
    """Assembled voice context for script generation.

    Carries all retrieval results, quality assessments, and
    observability metadata through the generation pipeline.
    """

    chunks_by_category: dict[str, list[RetrievedChunk]] = Field(
        default_factory=dict,
    )
    brand_voice_id: UUID | None = None
    voice_match_score: float = 0.0
    retrieved_chunk_count: int = 0
    dominant_tone: str = "Neutral"
    # Upgrade 8: primary + secondary pattern (conflict resolution)
    primary_pattern: str = ""
    secondary_pattern: str = ""
    top_patterns: list[str] = Field(default_factory=list)
    # Upgrade 9: capped at 5 + normalized
    vocabulary_hints: list[str] = Field(default_factory=list)
    hook_style_hints: list[str] = Field(default_factory=list)
    pacing_hints: list[str] = Field(default_factory=list)
    cta_style_hints: list[str] = Field(default_factory=list)
    # Upgrade 5: visible metadata
    voice_confidence_used: int = 0
    prior_script_count: int = 0
    # Upgrade 6: A/B tracking
    voice_context_enabled: bool = True
    # Upgrade 12: retrieval strength & mode
    retrieval_strength: str = "strong"  # "strong" | "weak" | "disabled" | "lexical_fallback"
    retrieval_mode: str = "semantic"  # "semantic" | "lexical_fallback" | "disabled"
    semantic_available: bool = False
    avg_similarity: float = 0.0
    # Upgrade 13: explicit reason when voice is disabled
    voice_disabled_reason: str = ""  # "no_voice_data" | "low_similarity" | "ab_override_off" | ""
    retrieved_examples: list[dict] = Field(default_factory=list)


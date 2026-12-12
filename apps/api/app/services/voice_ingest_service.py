"""Voice Clone ingestion pipeline orchestrator.

Automatically processes newly ingested content into meaningful voice chunks
linked to content_id, with optional semantic embeddings (never fake hash vectors)
and idempotent per-(content_id, processing_version) persistence.
"""

from __future__ import annotations

import logging
from collections import Counter
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from app.repos.brand_voice_repo import BrandVoiceRepository
from app.repos.usage_logs_repo import UsageLogsRepository
from app.repos.voice_embeddings_repo import VoiceEmbeddingsRepository
from app.schemas.voice import (
    BrandVoiceOut,
    EmbeddedChunk,
    VoiceIngestResponse,
)
from app.services.embedding_service import EmbeddingService
from app.services.voice_chunker import (
    analyze_sentence_style,
    chunk_script,
    derive_tone_map,
    extract_vocabulary,
)

logger = logging.getLogger(__name__)

VOICE_PROCESSING_VERSION = "voice-v2"


def _weighted_merge_tone_map(
    existing: dict[str, float],
    new: dict[str, float],
    existing_weight: int,
) -> dict[str, float]:
    if existing_weight <= 0 or not existing:
        return new
    all_tones = set(existing) | set(new)
    total_weight = existing_weight + 1
    return {
        tone: round((existing.get(tone, 0.0) * existing_weight + new.get(tone, 0.0)) / total_weight, 3)
        for tone in all_tones
    }


def _weighted_merge_vocabulary(
    existing: list[str],
    new: list[str],
    *,
    max_words: int = 60,
) -> list[str]:
    combined: Counter[str] = Counter()
    for i, word in enumerate(existing):
        combined[word] += max(2, len(existing) - i)
    for word in new:
        combined[word] += 1
    return [word for word, _ in combined.most_common(max_words)]


def _weighted_merge_sentence_style(
    existing: dict,
    new: dict,
    existing_weight: int,
) -> dict:
    if existing_weight <= 0 or not existing:
        return new
    total_weight = existing_weight + 1
    merged: dict = {}
    for key in set(existing) | set(new):
        old_val = existing.get(key, 0)
        new_val = new.get(key, 0)
        if isinstance(old_val, (int, float)) and isinstance(new_val, (int, float)):
            raw = (old_val * existing_weight + new_val) / total_weight
            merged[key] = round(raw, 2) if isinstance(raw, float) else raw
        else:
            merged[key] = new_val
    return merged


def _compute_voice_confidence(sample_count: int, total_tokens: int) -> int:
    base = min(85, 25 + sample_count * 6)
    token_bonus = min(10, total_tokens // 500)
    return min(95, base + token_bonus)


def _dominant_tone(tone_map: dict[str, float]) -> str:
    if not tone_map:
        return "Neutral"
    return max(tone_map, key=tone_map.get)  # type: ignore[arg-type]


class VoiceIngestService:
    """Pipeline orchestrator: chunk -> optional embed -> persist -> evolve voice."""

    def __init__(
        self,
        brand_voice_repo: BrandVoiceRepository,
        voice_embeddings_repo: VoiceEmbeddingsRepository,
        usage_logs_repo: UsageLogsRepository,
        embedding_service: EmbeddingService,
    ) -> None:
        self.brand_voice_repo = brand_voice_repo
        self.voice_embeddings_repo = voice_embeddings_repo
        self.usage_logs_repo = usage_logs_repo
        self.embedding_service = embedding_service

    async def ingest_content_item(
        self,
        *,
        user_id: UUID,
        content_id: UUID,
        raw_text: str,
        source_type: str = "upload",
        content_format: str = "unknown",
        language: str | None = None,
        sections: list[dict[str, Any]] | None = None,
        source_label: str | None = None,
        processing_version: str = VOICE_PROCESSING_VERSION,
    ) -> VoiceIngestResponse:
        """Idempotently ingest a single content item linked to content_id."""
        voice = await self.brand_voice_repo.get_or_create_default(user_id)

        already_done = await self.voice_embeddings_repo.exists_for_content_version(
            user_id=user_id,
            content_id=content_id,
            processing_version=processing_version,
        )
        if already_done:
            return VoiceIngestResponse(
                voice_id=voice.id,
                chunk_count=0,
                token_count=0,
                sample_count=voice.sample_count,
                dominant_tone=_dominant_tone(voice.tone_map),
                top_vocabulary_preview=voice.vocabulary[:10],
                voice_confidence=_compute_voice_confidence(voice.sample_count, 0),
            )

        # Clean up any older version chunks for this content_id before inserting
        await self.voice_embeddings_repo.delete_by_content_id(user_id=user_id, content_id=content_id)

        return await self._process_texts(
            user_id=user_id,
            voice=voice,
            items=[{
                "text": raw_text,
                "content_id": content_id,
                "source_type": source_type,
                "content_format": content_format,
                "language": language,
                "sections": sections,
            }],
            source_label=source_label,
            processing_version=processing_version,
        )

    async def ingest(
        self,
        user_id: UUID,
        script_texts: list[str],
        source_label: str | None = None,
    ) -> VoiceIngestResponse:
        """Ingest one or more raw script texts into the brand voice pipeline."""
        voice = await self.brand_voice_repo.get_or_create_default(user_id)
        items = [
            {
                "text": t,
                "content_id": None,
                "source_type": "upload",
                "content_format": "unknown",
                "language": None,
                "sections": None,
            }
            for t in script_texts
        ]
        return await self._process_texts(
            user_id=user_id,
            voice=voice,
            items=items,
            source_label=source_label,
            processing_version=VOICE_PROCESSING_VERSION,
        )

    async def _process_texts(
        self,
        *,
        user_id: UUID,
        voice: BrandVoiceOut,
        items: list[dict[str, Any]],
        source_label: str | None,
        processing_version: str,
    ) -> VoiceIngestResponse:
        batch_id = str(uuid4())
        ingested_at = datetime.now(tz=timezone.utc).isoformat()

        all_embedded: list[EmbeddedChunk] = []
        all_raw_text = ""
        total_token_count = 0
        non_empty_count = 0

        for idx, item in enumerate(items):
            text = (item.get("text") or "").strip()
            if not text:
                continue
            non_empty_count += 1
            all_raw_text += " " + text

            chunks = chunk_script(
                text,
                script_index=idx,
                sections=item.get("sections"),
                content_format=item.get("content_format") or "unknown",
                language=item.get("language"),
            )

            for chunk in chunks:
                vector, emb_status, emb_model, emb_tokens = self.embedding_service.get_semantic_embedding(chunk.text)
                chunk_metadata = {
                    **chunk.metadata,
                    "ingestion_batch_id": batch_id,
                    "ingested_at": ingested_at,
                    "embedding_status": emb_status,
                }
                if source_label:
                    chunk_metadata["source_label"] = source_label
                if item.get("content_id"):
                    chunk_metadata["content_id"] = str(item["content_id"])

                embedded = EmbeddedChunk(
                    text_chunk=chunk.text,
                    chunk_type=chunk.chunk_type,
                    source_type=item.get("source_type") or "upload",
                    content_id=item.get("content_id"),
                    content_format=item.get("content_format") or "unknown",
                    language=item.get("language"),
                    embedding_status=emb_status,
                    embedding_model=emb_model,
                    processing_version=processing_version,
                    token_count=chunk.token_count or emb_tokens,
                    embedding=vector,
                    metadata=chunk_metadata,
                )
                all_embedded.append(embedded)
                total_token_count += embedded.token_count

        if not all_embedded:
            return VoiceIngestResponse(
                voice_id=voice.id,
                chunk_count=0,
                token_count=0,
                sample_count=voice.sample_count,
                dominant_tone=_dominant_tone(voice.tone_map),
                top_vocabulary_preview=voice.vocabulary[:10],
                voice_confidence=_compute_voice_confidence(voice.sample_count, 0),
            )

        inserted = await self.voice_embeddings_repo.insert_chunks(
            user_id=user_id,
            voice_id=voice.id,
            chunks=all_embedded,
        )

        new_tone_map = derive_tone_map(all_raw_text)
        new_sentence_style = analyze_sentence_style(all_raw_text)
        new_vocab = extract_vocabulary(all_raw_text, top_n=40)

        merged_tone = _weighted_merge_tone_map(
            existing=voice.tone_map,
            new=new_tone_map,
            existing_weight=voice.sample_count,
        )
        merged_vocab = _weighted_merge_vocabulary(
            existing=voice.vocabulary,
            new=new_vocab,
        )
        merged_style = _weighted_merge_sentence_style(
            existing=voice.sentence_style,
            new=new_sentence_style,
            existing_weight=voice.sample_count,
        )

        new_sample_count = voice.sample_count + non_empty_count

        updated_voice = await self.brand_voice_repo.update_voice(
            voice_id=voice.id,
            tone_map=merged_tone,
            vocabulary=merged_vocab,
            sentence_style=merged_style,
            sample_count=new_sample_count,
        )

        try:
            await self.usage_logs_repo.log_action(
                user_id=user_id,
                action="voice_embedding_generated",
                resource_type="creator_voice_embeddings",
                resource_id=voice.id,
                metadata={
                    "chunk_count": inserted,
                    "token_count": total_token_count,
                    "source_type": "upload",
                    "batch_id": batch_id,
                    "script_count": non_empty_count,
                    "semantic_embeddings_ready": any(c.embedding_status == "ready" for c in all_embedded),
                },
            )
        except Exception as exc:
            logger.debug("Non-fatal usage log error during voice ingest: %s", exc)

        confidence = _compute_voice_confidence(new_sample_count, total_token_count)
        return VoiceIngestResponse(
            voice_id=updated_voice.id,
            chunk_count=inserted,
            token_count=total_token_count,
            sample_count=new_sample_count,
            dominant_tone=_dominant_tone(merged_tone),
            top_vocabulary_preview=merged_vocab[:10],
            voice_confidence=confidence,
        )

    async def get_voice_profile(self, user_id: UUID) -> BrandVoiceOut | None:
        return await self.brand_voice_repo.get_default(user_id)

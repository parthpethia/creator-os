"""Voice Clone ingestion pipeline orchestrator.

Wires together chunking, embedding, and persistence to transform raw
creator content into structured Brand Intelligence.

Key refinements:
  • Weighted brand voice evolution (tone_map / vocabulary / sentence_style
    merge proportionally to existing sample_count)
  • Ingestion batch metadata (batch_id, ingested_at, source_label) on
    every embedded chunk for future rollback and auditing
  • Creator truth preservation (original_script_excerpt, chunk_position)
  • Voice confidence score based on sample depth
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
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


# ---------------------------------------------------------------------------
# Weighted merge helpers
# ---------------------------------------------------------------------------


def _weighted_merge_tone_map(
    existing: dict[str, float],
    new: dict[str, float],
    existing_weight: int,
) -> dict[str, float]:
    """Merge tone maps with proportional weighting.

    Existing voice data is weighted by sample_count so the voice
    evolves gradually rather than swinging aggressively on each ingestion.
    """
    if existing_weight <= 0 or not existing:
        return new

    all_tones = set(existing) | set(new)
    total_weight = existing_weight + 1  # new batch counts as 1 unit
    merged: dict[str, float] = {}

    for tone in all_tones:
        old_val = existing.get(tone, 0.0) * existing_weight
        new_val = new.get(tone, 0.0)
        merged[tone] = round((old_val + new_val) / total_weight, 3)

    return merged


def _weighted_merge_vocabulary(
    existing: list[str],
    new: list[str],
    *,
    max_words: int = 60,
) -> list[str]:
    """Merge vocabulary lists, preserving established words.

    New words are appended but don't displace existing vocabulary.
    """
    # Use a counter to track frequency across ingestions.
    combined: Counter[str] = Counter()
    # Existing words get a frequency boost proportional to their position.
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
    """Merge sentence style metrics with proportional weighting."""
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
    """Derive a voice confidence score from sample depth.

    Scales from ~30 (1 sample) to ~95 (many samples with rich content).
    """
    base = min(90, 30 + sample_count * 6)
    token_bonus = min(10, total_tokens // 500)
    return min(98, base + token_bonus)


def _dominant_tone(tone_map: dict[str, float]) -> str:
    """Return the highest-scored tone name."""
    if not tone_map:
        return "Neutral"
    return max(tone_map, key=tone_map.get)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------


class VoiceIngestService:
    """Pipeline orchestrator: chunk → embed → persist → evolve voice."""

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

    async def ingest(
        self,
        user_id: UUID,
        script_texts: list[str],
        source_label: str | None = None,
    ) -> VoiceIngestResponse:
        """Run the full voice ingestion pipeline.

        1. Get or create default brand voice
        2. Chunk each script (hook / body / CTA / vocabulary)
        3. Generate embeddings for each chunk
        4. Persist to creator_voice_embeddings with batch metadata
        5. Weighted-merge tone_map, vocabulary, sentence_style
        6. Update brand_voice
        7. Log to usage_logs
        8. Return enriched response
        """
        # --- 1. Brand voice ---
        voice = await self.brand_voice_repo.get_or_create_default(user_id)

        # --- Batch metadata for every chunk in this ingestion ---
        batch_id = str(uuid4())
        ingested_at = datetime.now(tz=timezone.utc).isoformat()

        # --- 2 & 3. Chunk + embed ---
        all_embedded: list[EmbeddedChunk] = []
        all_raw_text = ""
        all_vocab: list[str] = []
        total_token_count = 0

        for idx, raw_text in enumerate(script_texts):
            text = raw_text.strip()
            if not text:
                continue

            all_raw_text += " " + text

            # Chunk the script.
            chunks = chunk_script(text, script_index=idx)

            for chunk in chunks:
                # Generate embedding.
                embedding = self.embedding_service.generate_embedding(chunk.text)

                # Enrich metadata with ingestion-level tracking.
                chunk_metadata = {
                    **chunk.metadata,
                    "ingestion_batch_id": batch_id,
                    "ingested_at": ingested_at,
                }
                if source_label:
                    chunk_metadata["source_label"] = source_label

                embedded = EmbeddedChunk(
                    text_chunk=chunk.text,
                    chunk_type=chunk.chunk_type,
                    source_type="upload",
                    token_count=chunk.token_count,
                    embedding=embedding,
                    metadata=chunk_metadata,
                )
                all_embedded.append(embedded)
                total_token_count += chunk.token_count

                # Collect vocabulary from vocab chunks.
                if chunk.chunk_type == "vocabulary":
                    all_vocab.extend(chunk.metadata.get("vocabulary_words", []))

        if not all_embedded:
            return VoiceIngestResponse(
                voice_id=voice.id,
                chunk_count=0,
                token_count=0,
                sample_count=voice.sample_count,
                dominant_tone=_dominant_tone(voice.tone_map),
                top_vocabulary_preview=voice.vocabulary[:10],
                voice_confidence=_compute_voice_confidence(
                    voice.sample_count, 0,
                ),
            )

        # --- 4. Persist embedded chunks ---
        inserted = await self.voice_embeddings_repo.insert_chunks(
            user_id=user_id,
            voice_id=voice.id,
            chunks=all_embedded,
        )

        # --- 5. Derive new analysis from this batch ---
        new_tone_map = derive_tone_map(all_raw_text)
        new_sentence_style = analyze_sentence_style(all_raw_text)
        new_vocab = extract_vocabulary(all_raw_text, top_n=40)

        # --- Weighted merge ---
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

        new_sample_count = voice.sample_count + len(script_texts)

        # --- 6. Update brand voice ---
        updated_voice = await self.brand_voice_repo.update_voice(
            voice_id=voice.id,
            tone_map=merged_tone,
            vocabulary=merged_vocab,
            sentence_style=merged_style,
            sample_count=new_sample_count,
        )

        # --- 7. Log to usage_logs ---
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
                "script_count": len(script_texts),
            },
        )

        # --- 8. Enriched response ---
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
        """Return the current default brand voice for a user."""
        return await self.brand_voice_repo.get_default(user_id)

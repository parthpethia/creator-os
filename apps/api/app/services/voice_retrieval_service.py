"""Voice retrieval pipeline orchestrator (Sprint 4).

Retrieves creator voice chunks, ranks them by app-side cosine similarity,
deduplicates, detects style patterns, computes influence weights, and
assembles a VoiceContext for script generation.

Implements upgrades:
  1. App-side retrieval (no RPC)
  2. Deduplication (MD5 + Jaccard)
  3. Style pattern detection (7-pattern taxonomy)
  4. Similarity-weighted influence
  7. Quality floor enforcement
  8. Primary/secondary pattern conflict resolution
  9. Vocabulary cap
  12. Retrieval strength labeling
  13. Disabled reason tracking
  14. Vocabulary normalization (suffix-group dedup)
  15. Comparison metadata assembly
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import datetime, timezone
from uuid import UUID

from app.core.config import Settings
from app.repos.brand_voice_repo import BrandVoiceRepository
from app.repos.voice_embeddings_repo import VoiceEmbeddingsRepository
from app.schemas.voice import (
    RetrievedChunk,
    StylePattern,
    VoiceContext,
)
from app.services.embedding_service import EmbeddingService


class VoiceRetrievalService:
    """Retrieve + rank + deduplicate + weight creator voice chunks."""

    def __init__(
        self,
        voice_embeddings_repo: VoiceEmbeddingsRepository,
        brand_voice_repo: BrandVoiceRepository,
        embedding_service: EmbeddingService,
        settings: Settings,
    ) -> None:
        self.voice_embeddings_repo = voice_embeddings_repo
        self.brand_voice_repo = brand_voice_repo
        self.embedding_service = embedding_service
        self.settings = settings

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def retrieve_voice_context(
        self,
        user_id: UUID,
        topic_text: str,
    ) -> VoiceContext:
        """Full retrieval pipeline.

        1. Fetch brand_voice + all chunks for user
        2. Generate query embedding from topic_text
        3. Compute cosine similarity per chunk (app-side)
        4. Filter by threshold
        5. Deduplicate
        6. Per-category top-k selection
        7. Compute avg_similarity → apply quality floor
        8. Compute influence weights (dampened if quality=weak)
        9. Detect style patterns → resolve primary/secondary
        10. Normalize + cap vocabulary
        11. Assemble VoiceContext with full observability metadata
        """
        retrieval_ts = datetime.now(tz=timezone.utc).isoformat()

        # --- 1. Fetch brand voice + chunks ---
        voice = await self.brand_voice_repo.get_default(user_id)
        if not voice:
            return VoiceContext(
                retrieval_strength="disabled",
                voice_disabled_reason="no_voice_data",
                voice_context_enabled=True,
            )

        raw_chunks = await self.voice_embeddings_repo.fetch_all_chunks(
            user_id=user_id,
            voice_id=voice.id,
        )

        if not raw_chunks:
            return VoiceContext(
                brand_voice_id=voice.id,
                voice_confidence_used=self._compute_voice_confidence(
                    voice.sample_count, 0,
                ),
                prior_script_count=voice.sample_count,
                retrieval_strength="disabled",
                voice_disabled_reason="no_voice_data",
                voice_context_enabled=True,
            )

        # --- 2. Generate query embedding ---
        query_embedding = self.embedding_service.generate_embedding(topic_text)

        # --- 3. Compute cosine similarity per chunk ---
        scored_chunks: list[dict] = []
        for chunk in raw_chunks:
            embedding = chunk.get("embedding")
            if not embedding:
                continue
            # Handle embedding stored as string (pgvector text repr).
            if isinstance(embedding, str):
                try:
                    embedding = json.loads(embedding)
                except (json.JSONDecodeError, TypeError):
                    continue

            similarity = self._cosine_similarity(query_embedding, embedding)
            chunk["_similarity"] = similarity
            scored_chunks.append(chunk)

        # --- 4. Filter by threshold ---
        threshold = self.settings.voice_similarity_threshold
        filtered = [c for c in scored_chunks if c["_similarity"] >= threshold]

        # If nothing passes threshold, use all scored for quality floor check.
        if not filtered:
            filtered = scored_chunks

        # --- 5. Deduplicate ---
        deduped = self._deduplicate_chunks(filtered)

        # --- 6. Per-category top-k ---
        categories = self.settings.voice_retrieval_categories
        per_cat_k = self.settings.voice_retrieval_per_category
        chunks_by_category: dict[str, list[dict]] = {}

        for cat in categories:
            cat_chunks = [c for c in deduped if c.get("chunk_type") == cat]
            cat_chunks.sort(key=lambda c: c["_similarity"], reverse=True)
            chunks_by_category[cat] = cat_chunks[:per_cat_k]

        # Flatten for aggregate stats.
        all_selected = [c for cs in chunks_by_category.values() for c in cs]

        if not all_selected:
            return VoiceContext(
                brand_voice_id=voice.id,
                voice_confidence_used=self._compute_voice_confidence(
                    voice.sample_count, 0,
                ),
                prior_script_count=voice.sample_count,
                retrieval_strength="disabled",
                voice_disabled_reason="no_voice_data",
                voice_context_enabled=True,
            )

        # --- 7. Compute avg_similarity → quality floor ---
        avg_sim = sum(c["_similarity"] for c in all_selected) / len(all_selected)
        strength, dampening, disabled_reason = self._apply_quality_floor(avg_sim)

        if strength == "disabled":
            return VoiceContext(
                brand_voice_id=voice.id,
                voice_confidence_used=self._compute_voice_confidence(
                    voice.sample_count, 0,
                ),
                prior_script_count=voice.sample_count,
                retrieved_chunk_count=len(all_selected),
                avg_similarity=round(avg_sim, 4),
                retrieval_strength="disabled",
                voice_disabled_reason=disabled_reason,
                voice_context_enabled=True,
            )

        # --- 8. Build RetrievedChunks with influence weights ---
        result_by_category: dict[str, list[RetrievedChunk]] = {}

        for cat, cat_chunks in chunks_by_category.items():
            retrieved: list[RetrievedChunk] = []
            for rank, chunk in enumerate(cat_chunks):
                raw_weight = self._compute_influence_weight(
                    chunk["_similarity"], rank,
                )
                weight = round(raw_weight * dampening, 4)
                patterns = self._detect_style_patterns(chunk["text_chunk"])

                meta = chunk.get("metadata", {})
                if isinstance(meta, str):
                    try:
                        meta = json.loads(meta)
                    except (json.JSONDecodeError, TypeError):
                        meta = {}

                retrieved.append(RetrievedChunk(
                    text=chunk["text_chunk"],
                    chunk_type=chunk.get("chunk_type", cat),
                    similarity=round(chunk["_similarity"], 4),
                    weight=weight,
                    detected_patterns=[p.value for p in patterns],
                    metadata=meta,
                ))
            if retrieved:
                result_by_category[cat] = retrieved

        # --- 9. Resolve primary/secondary patterns ---
        primary, secondary = self._resolve_dominant_patterns(result_by_category)
        top_patterns = [p for p in [primary, secondary] if p]

        # --- 10. Build vocabulary hints (normalized + capped) ---
        vocab_words: list[str] = []
        for chunk in result_by_category.get("vocabulary", []):
            words = chunk.metadata.get("vocabulary_words", [])
            if isinstance(words, list):
                vocab_words.extend(words)
        vocabulary_hints = self._normalize_vocabulary(
            vocab_words,
            max_hints=self.settings.voice_max_vocabulary_hints,
        )

        # --- Build style hints from relevant categories ---
        hook_hints = [
            c.detected_patterns[0]
            for c in result_by_category.get("hook", [])
            if c.detected_patterns
        ]
        cta_hints = [
            c.detected_patterns[0]
            for c in result_by_category.get("cta", [])
            if c.detected_patterns
        ]

        # Pacing hints from body chunks.
        pacing_hints: list[str] = []
        for chunk in result_by_category.get("body", []):
            words = chunk.text.split()
            avg_len = len(words)
            if avg_len < 30:
                pacing_hints.append("short-punchy")
            elif avg_len > 80:
                pacing_hints.append("long-detailed")
            else:
                pacing_hints.append("medium-balanced")

        # --- Dominant tone from brand voice ---
        dominant_tone = "Neutral"
        if voice.tone_map:
            dominant_tone = max(voice.tone_map, key=voice.tone_map.get)  # type: ignore[arg-type]

        # --- Total chunk count ---
        total_chunks = sum(len(cs) for cs in result_by_category.values())

        # --- 11. Assemble VoiceContext ---
        return VoiceContext(
            chunks_by_category=result_by_category,
            brand_voice_id=voice.id,
            voice_match_score=round(avg_sim * 100, 1),
            retrieved_chunk_count=total_chunks,
            dominant_tone=dominant_tone,
            primary_pattern=primary,
            secondary_pattern=secondary,
            top_patterns=top_patterns,
            vocabulary_hints=vocabulary_hints,
            hook_style_hints=hook_hints,
            pacing_hints=pacing_hints,
            cta_style_hints=cta_hints,
            voice_confidence_used=self._compute_voice_confidence(
                voice.sample_count,
                sum(c.get("token_count", 0) for c in all_selected),
            ),
            prior_script_count=voice.sample_count,
            voice_context_enabled=True,
            retrieval_strength=strength,
            avg_similarity=round(avg_sim, 4),
            voice_disabled_reason="",
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _cosine_similarity(a: list[float], b: list[float]) -> float:
        """Compute cosine similarity between two vectors."""
        if len(a) != len(b):
            return 0.0
        dot = sum(x * y for x, y in zip(a, b))
        mag_a = math.sqrt(sum(x * x for x in a))
        mag_b = math.sqrt(sum(x * x for x in b))
        if mag_a == 0 or mag_b == 0:
            return 0.0
        return dot / (mag_a * mag_b)

    @staticmethod
    def _deduplicate_chunks(chunks: list[dict]) -> list[dict]:
        """Remove near-duplicate chunks using text hash + Jaccard overlap.

        Two dedup strategies:
          1. Exact text hash match (fast)
          2. Jaccard word overlap > 0.85 (catches rephrased duplicates)
        """
        seen_hashes: set[str] = set()
        unique: list[dict] = []

        for chunk in chunks:
            text = chunk.get("text_chunk", "").strip().lower()
            text_hash = hashlib.md5(text.encode()).hexdigest()

            if text_hash in seen_hashes:
                continue

            # Jaccard overlap check against existing unique chunks.
            words_new = set(text.split())
            is_dup = False
            for existing in unique:
                words_existing = set(
                    existing.get("text_chunk", "").strip().lower().split()
                )
                intersection = words_new & words_existing
                union = words_new | words_existing
                if union and len(intersection) / len(union) > 0.85:
                    is_dup = True
                    break

            if not is_dup:
                seen_hashes.add(text_hash)
                unique.append(chunk)

        return unique

    @staticmethod
    def _compute_influence_weight(
        similarity: float,
        category_rank: int,
    ) -> float:
        """Higher similarity + higher rank → more influence.

        Weight formula: similarity² × rank_decay.
        Squaring similarity amplifies the gap between 0.85 and 0.70 matches.
        """
        rank_decay = 1.0 / (1 + category_rank * 0.3)
        return round(similarity * similarity * rank_decay, 4)

    @staticmethod
    def _detect_style_patterns(text: str) -> list[StylePattern]:
        """Classify chunk text into explicit taxonomy patterns."""
        patterns: list[StylePattern] = []
        lower = text.lower()

        if "?" in text[:80]:
            patterns.append(StylePattern.QUESTION)
        if re.search(r"\b(stop|never|nobody|myth|wrong|overrated)\b", lower):
            patterns.append(StylePattern.CONTRARIAN)
        if re.search(r"\b\d+\s+(ways?|steps?|tips?|mistakes?|reasons?|things?)\b", lower):
            patterns.append(StylePattern.LISTICLE)
        if re.search(r"\b(when i|i remember|years? ago|my story|back when|once)\b", lower):
            patterns.append(StylePattern.STORY)
        if re.search(r"\b(comment|drop a|reply|let me know)\b", lower):
            patterns.append(StylePattern.COMMENT_CTA)
        if re.search(r"\b(save this|save for|bookmark)\b", lower):
            patterns.append(StylePattern.SAVE_CTA)
        if re.search(r"\b(follow for|subscribe|join)\b", lower):
            patterns.append(StylePattern.AUTHORITY_CTA)

        return patterns

    @staticmethod
    def _resolve_dominant_patterns(
        chunks_by_category: dict[str, list[RetrievedChunk]],
    ) -> tuple[str, str]:
        """Resolve primary + secondary style pattern using weighted voting.

        Each chunk's detected patterns vote, weighted by chunk.weight.
        Returns (primary_pattern, secondary_pattern).
        """
        votes: dict[str, float] = {}
        for chunks in chunks_by_category.values():
            for chunk in chunks:
                for pattern in chunk.detected_patterns:
                    votes[pattern] = votes.get(pattern, 0) + chunk.weight

        if not votes:
            return "", ""

        ranked = sorted(votes.items(), key=lambda x: x[1], reverse=True)
        primary = ranked[0][0]
        secondary = ranked[1][0] if len(ranked) > 1 else ""
        return primary, secondary

    @staticmethod
    def _normalize_vocabulary(
        words: list[str],
        max_hints: int = 5,
    ) -> list[str]:
        """Deduplicate near-variant vocabulary before capping.

        Groups words by stem-prefix (first 5 chars) and keeps the
        shortest form per group. Prevents 'strategy'/'strategies'/'strategic'
        from consuming 3 of 5 slots.
        """
        if not words:
            return []

        groups: dict[str, str] = {}  # prefix → shortest word
        for word in words:
            prefix = word[:5].lower()
            if prefix not in groups or len(word) < len(groups[prefix]):
                groups[prefix] = word

        # Preserve original ordering (by weight/frequency).
        seen_prefixes: set[str] = set()
        normalized: list[str] = []
        for word in words:
            prefix = word[:5].lower()
            if prefix not in seen_prefixes:
                seen_prefixes.add(prefix)
                normalized.append(groups[prefix])
            if len(normalized) >= max_hints:
                break

        return normalized

    def _apply_quality_floor(
        self,
        avg_similarity: float,
    ) -> tuple[str, float, str]:
        """Evaluate retrieval strength and compute dampening factor.

        Returns (strength_label, dampening_multiplier, disabled_reason):
          - "strong":   avg >= threshold      → 1.0, ""
          - "weak":     avg >= quality_floor   → 0.4, ""
          - "disabled": avg < quality_floor    → 0.0, "low_similarity"
        """
        if avg_similarity >= self.settings.voice_similarity_threshold:
            return "strong", 1.0, ""
        elif avg_similarity >= self.settings.voice_quality_floor:
            return "weak", 0.4, ""
        else:
            return "disabled", 0.0, "low_similarity"

    @staticmethod
    def _compute_voice_confidence(sample_count: int, total_tokens: int) -> int:
        """Derive a voice confidence score from sample depth.

        Scales from ~30 (1 sample) to ~95 (many samples with rich content).
        """
        base = min(90, 30 + sample_count * 6)
        token_bonus = min(10, total_tokens // 500)
        return min(98, base + token_bonus)

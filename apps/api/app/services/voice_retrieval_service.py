"""Voice retrieval pipeline orchestrator.

Retrieves creator voice chunks via real semantic cosine similarity when an
embedding provider + compatible embeddings exist, or falls back transparently
to lexical/format-aware retrieval without fabricating fake similarity scores.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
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


def _normalize_format_label(fmt: str | None) -> str:
    if not fmt:
        return "unknown"
    return fmt.strip().lower().replace("-", "_")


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

    async def retrieve_voice_context(
        self,
        user_id: UUID,
        topic_text: str,
        *,
        target_format: str | None = None,
    ) -> VoiceContext:
        voice = await self.brand_voice_repo.get_default(user_id)
        if not voice:
            return VoiceContext(
                retrieval_strength="disabled",
                retrieval_mode="disabled",
                semantic_available=False,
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
                voice_confidence_used=self._compute_voice_confidence(voice.sample_count, 0),
                prior_script_count=voice.sample_count,
                retrieval_strength="disabled",
                retrieval_mode="disabled",
                semantic_available=False,
                voice_disabled_reason="no_voice_data",
                voice_context_enabled=True,
            )

        # Check whether real semantic embeddings are available for query & stored chunks
        query_vector, query_status, query_model, _ = self.embedding_service.get_semantic_embedding(topic_text)
        semantic_chunks_present = any(
            c.get("embedding_status") == "ready"
            and c.get("embedding")
            and (not c.get("embedding_model") or c.get("embedding_model") == query_model)
            for c in raw_chunks
        )
        use_semantic = (query_vector is not None and query_status == "ready" and semantic_chunks_present)

        norm_target_format = _normalize_format_label(target_format)
        scored_chunks: list[dict] = []

        if use_semantic and query_vector is not None:
            for chunk in raw_chunks:
                if chunk.get("embedding_status") != "ready":
                    continue
                if chunk.get("embedding_model") and query_model and chunk.get("embedding_model") != query_model:
                    continue
                emb = chunk.get("embedding")
                if not emb:
                    continue
                if isinstance(emb, str):
                    try:
                        emb = json.loads(emb)
                    except (json.JSONDecodeError, TypeError):
                        continue
                sim = self._cosine_similarity(query_vector, emb)
                # Gentle boost for same-format examples without falsifying similarity
                chunk_fmt = _normalize_format_label(chunk.get("content_format"))
                format_bonus = 0.05 if (norm_target_format != "unknown" and chunk_fmt == norm_target_format) else 0.0
                chunk["_score"] = sim + format_bonus
                chunk["_similarity"] = sim
                scored_chunks.append(chunk)

        if not scored_chunks:
            # Explicit lexical fallback (never computes fake vector cosine scores)
            use_semantic = False
            query_terms = set(re.findall(r"[a-zA-Z]{3,}", (topic_text or "").lower()))
            for chunk in raw_chunks:
                text = (chunk.get("text_chunk") or "").lower()
                chunk_terms = set(re.findall(r"[a-zA-Z]{3,}", text))
                overlap = len(query_terms & chunk_terms) / max(1, len(query_terms)) if query_terms else 0.0
                chunk_fmt = _normalize_format_label(chunk.get("content_format"))
                format_bonus = 0.35 if (norm_target_format != "unknown" and chunk_fmt == norm_target_format) else 0.0
                type_bonus = 0.15 if chunk.get("chunk_type") in ("hook", "storytelling", "explanation", "example", "cta") else 0.0
                chunk["_score"] = round(overlap + format_bonus + type_bonus, 4)
                chunk["_similarity"] = 0.0  # Honest 0.0 — no fake vector similarity
                scored_chunks.append(chunk)

        deduped = self._deduplicate_chunks(scored_chunks)

        # Map semantic chunk types cleanly into retrieval buckets
        category_aliases = {
            "hook": {"hook"},
            "body": {"body", "explanation", "storytelling", "example", "conversational"},
            "cta": {"cta"},
            "vocabulary": {"vocabulary"},
        }
        per_cat_k = self.settings.voice_retrieval_per_category
        chunks_by_category: dict[str, list[dict]] = {}

        for cat, accepted_types in category_aliases.items():
            cat_chunks = [c for c in deduped if c.get("chunk_type") in accepted_types]
            cat_chunks.sort(key=lambda c: c["_score"], reverse=True)
            chunks_by_category[cat] = cat_chunks[:per_cat_k]

        all_selected = [c for cs in chunks_by_category.values() for c in cs]
        if not all_selected:
            return VoiceContext(
                brand_voice_id=voice.id,
                voice_confidence_used=self._compute_voice_confidence(voice.sample_count, 0),
                prior_script_count=voice.sample_count,
                retrieval_strength="disabled",
                retrieval_mode="disabled",
                semantic_available=use_semantic,
                voice_disabled_reason="no_voice_data",
                voice_context_enabled=True,
            )

        if use_semantic:
            avg_sim = sum(c["_similarity"] for c in all_selected) / len(all_selected)
            strength, dampening, disabled_reason = self._apply_quality_floor(avg_sim)
            retrieval_mode = "semantic"
        else:
            avg_sim = 0.0
            strength = "lexical_fallback"
            dampening = 0.8
            disabled_reason = ""
            retrieval_mode = "lexical_fallback"

        if strength == "disabled":
            return VoiceContext(
                brand_voice_id=voice.id,
                voice_confidence_used=self._compute_voice_confidence(voice.sample_count, 0),
                prior_script_count=voice.sample_count,
                retrieved_chunk_count=len(all_selected),
                avg_similarity=round(avg_sim, 4),
                retrieval_strength="disabled",
                retrieval_mode="disabled",
                semantic_available=use_semantic,
                voice_disabled_reason=disabled_reason,
                voice_context_enabled=True,
            )

        result_by_category: dict[str, list[RetrievedChunk]] = {}
        curated_examples: list[dict] = []

        for cat, cat_chunks in chunks_by_category.items():
            retrieved: list[RetrievedChunk] = []
            for rank, chunk in enumerate(cat_chunks):
                base_score = chunk["_similarity"] if use_semantic else max(0.3, chunk["_score"])
                raw_weight = self._compute_influence_weight(base_score, rank)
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
                if cat != "vocabulary" and len(curated_examples) < 3:
                    curated_examples.append({
                        "chunk_type": chunk.get("chunk_type", cat),
                        "text": chunk["text_chunk"][:450],
                        "content_format": chunk.get("content_format") or meta.get("content_format") or "unknown",
                        "content_id": str(chunk.get("content_id") or meta.get("content_id") or ""),
                    })
            if retrieved:
                result_by_category[cat] = retrieved

        primary, secondary = self._resolve_dominant_patterns(result_by_category)
        top_patterns = [p for p in [primary, secondary] if p]

        vocab_words: list[str] = []
        for chunk in result_by_category.get("vocabulary", []):
            words = chunk.metadata.get("vocabulary_words", [])
            if isinstance(words, list):
                vocab_words.extend(words)
        if not vocab_words and voice.vocabulary:
            vocab_words.extend(voice.vocabulary)
        vocabulary_hints = self._normalize_vocabulary(
            vocab_words,
            max_hints=self.settings.voice_max_vocabulary_hints,
        )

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

        pacing_hints: list[str] = []
        for chunk in result_by_category.get("body", []):
            words = chunk.text.split()
            if len(words) < 30:
                pacing_hints.append("short-punchy")
            elif len(words) > 80:
                pacing_hints.append("long-detailed")
            else:
                pacing_hints.append("medium-balanced")

        dominant_tone = "Neutral"
        if voice.tone_map:
            dominant_tone = max(voice.tone_map, key=voice.tone_map.get)  # type: ignore[arg-type]

        total_chunks = sum(len(cs) for cs in result_by_category.values())

        return VoiceContext(
            chunks_by_category=result_by_category,
            brand_voice_id=voice.id,
            voice_match_score=round(avg_sim * 100, 1) if use_semantic else 0.0,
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
            retrieval_mode=retrieval_mode,
            semantic_available=use_semantic,
            avg_similarity=round(avg_sim, 4),
            voice_disabled_reason="",
            retrieved_examples=curated_examples,
        )

    @staticmethod
    def _cosine_similarity(a: list[float], b: list[float]) -> float:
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
        seen_hashes: set[str] = set()
        unique: list[dict] = []
        for chunk in chunks:
            text = chunk.get("text_chunk", "").strip().lower()
            text_hash = hashlib.md5(text.encode()).hexdigest()
            if text_hash in seen_hashes:
                continue
            words_new = set(text.split())
            is_dup = False
            for existing in unique:
                words_existing = set(existing.get("text_chunk", "").strip().lower().split())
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
    def _compute_influence_weight(similarity: float, category_rank: int) -> float:
        rank_decay = 1.0 / (1 + category_rank * 0.3)
        return round(similarity * similarity * rank_decay, 4)

    @staticmethod
    def _detect_style_patterns(text: str) -> list[StylePattern]:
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
    def _resolve_dominant_patterns(chunks_by_category: dict[str, list[RetrievedChunk]]) -> tuple[str, str]:
        votes: dict[str, float] = {}
        for chunks in chunks_by_category.values():
            for chunk in chunks:
                for pattern in chunk.detected_patterns:
                    votes[pattern] = votes.get(pattern, 0) + chunk.weight
        if not votes:
            return "", ""
        ranked = sorted(votes.items(), key=lambda x: x[1], reverse=True)
        return ranked[0][0], (ranked[1][0] if len(ranked) > 1 else "")

    @staticmethod
    def _normalize_vocabulary(words: list[str], max_hints: int = 5) -> list[str]:
        if not words:
            return []
        groups: dict[str, str] = {}
        for word in words:
            prefix = word[:5].lower()
            if prefix not in groups or len(word) < len(groups[prefix]):
                groups[prefix] = word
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

    def _apply_quality_floor(self, avg_similarity: float) -> tuple[str, float, str]:
        if avg_similarity >= self.settings.voice_similarity_threshold:
            return "strong", 1.0, ""
        if avg_similarity >= self.settings.voice_quality_floor:
            return "weak", 0.4, ""
        return "disabled", 0.0, "low_similarity"

    @staticmethod
    def _compute_voice_confidence(sample_count: int, total_tokens: int) -> int:
        base = min(85, 25 + sample_count * 6)
        token_bonus = min(10, total_tokens // 500)
        return min(95, base + token_bonus)

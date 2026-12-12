"""Hybrid Content Understanding Service.

Performs per-content classification (format, type, POV), structural segmentation
(preserving order & timestamps), and separated creator-identity signal extraction
with optional LLM enrichment and explicit deterministic fallback.
"""

from __future__ import annotations

import json
import logging
import re
from collections import Counter
from typing import Any

from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.services.voice_chunker import (
    _split_sentences,
    analyze_sentence_style,
    derive_tone_map,
    extract_vocabulary,
)

logger = logging.getLogger(__name__)

PROCESSING_VERSION = "understanding-v2"

_FIRST_PERSON_RE = re.compile(r"\b(i|i'm|i've|i'll|i'd|my|me|mine|we|we're|we've|our|us)\b", re.IGNORECASE)
_SECOND_PERSON_RE = re.compile(r"\b(you|you're|you've|you'll|your|yours)\b", re.IGNORECASE)
_THIRD_PERSON_RE = re.compile(r"\b(they|them|their|people|creators|founders|most people|everyone|he|she|his|her)\b", re.IGNORECASE)
_NARRATIVE_CUE_RE = re.compile(r"\b(when i|last year|the day i|once i|back when|storytime|i remember|years ago)\b", re.IGNORECASE)
_SLIDE_CUE_RE = re.compile(r"\b(slide\s+\d+|carousel)\b", re.IGNORECASE)
_THREAD_CUE_RE = re.compile(r"(^|\n)\s*(post\s+\d+|\d+/|\d+\.)", re.IGNORECASE)
_EXAMPLE_CUE_RE = re.compile(r"\b(for example|for instance|case study|here's an example|let's look at|imagine)\b", re.IGNORECASE)
_TRANSITION_CUE_RE = re.compile(r"\b(here's the thing|now|next|which brings us to|but here's|on the other hand|so how do)\b", re.IGNORECASE)
_ARGUMENT_CUE_RE = re.compile(r"\b(because|the reason|that means|therefore|proof|data shows|evidence)\b", re.IGNORECASE)
_CTA_CUE_RE = re.compile(r"\b(comment|save this|subscribe|follow|share this|link in|dm me|reply|try this|download)\b", re.IGNORECASE)


class LlmSectionItem(BaseModel):
    section_type: str
    text: str


class LlmContentUnderstandingSchema(BaseModel):
    content_type: str = "unknown"
    pov_type: str = "unknown"
    tone_traits: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    hook_style: str | None = None
    speaking_vs_writing: str | None = None
    sections: list[LlmSectionItem] = Field(default_factory=list)


def normalize_content_text(raw_text: str) -> str:
    """Normalize text for hashing and analysis without mutating raw_text."""
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in (raw_text or "").replace("\r\n", "\n").split("\n")]
    collapsed = "\n".join(line for line in lines if line)
    return collapsed.strip()


def classify_content_format_and_type(
    *,
    normalized_text: str,
    source_type: str,
    url_format: str | None = None,
    duration_seconds: int | None = None,
    title: str | None = None,
) -> tuple[str, str]:
    """Classify per-content format (short_form|long_form|mixed|unknown) and type."""
    words = len(normalized_text.split())
    lower = f"{title or ''}\n{normalized_text}".lower()

    # 1. Explicit structural formats (carousel / thread)
    if _SLIDE_CUE_RE.search(lower):
        return "short_form", "carousel"
    if _THREAD_CUE_RE.search(normalized_text) and words < 600:
        return "short_form", "thread"

    # 2. Duration takes precedence over URL shape (handles contradictions safely)
    if duration_seconds is not None and duration_seconds > 0:
        if duration_seconds <= 90:
            c_type = "short" if source_type in ("youtube", "youtube_video") else "reel"
            return "short_form", c_type
        return "long_form", ("long_video" if source_type in ("youtube", "youtube_video") else "script")

    # 3. URL format hint when duration is unavailable
    if url_format == "shorts":
        return "short_form", "short"

    # 4. Word count heuristic (honest unknown in ambiguous middle zone)
    if words >= 450:
        c_type = "long_video" if source_type in ("youtube", "youtube_video") else ("article" if source_type in ("pdf", "docx") else "script")
        return "long_form", c_type
    if 0 < words <= 220:
        return "short_form", ("short" if source_type in ("youtube", "youtube_video") else "script")

    if source_type in ("youtube", "youtube_video"):
        return "unknown", "unknown"
    return "unknown", "script" if words > 0 else "unknown"


def classify_pov(normalized_text: str) -> tuple[str, dict[str, Any]]:
    """Classify narrative point-of-view independently from content length/format."""
    words = normalized_text.split()
    if len(words) < 12:
        return "unknown", {"first_person_hits": 0, "second_person_hits": 0, "third_person_hits": 0}

    first_hits = len(_FIRST_PERSON_RE.findall(normalized_text))
    second_hits = len(_SECOND_PERSON_RE.findall(normalized_text))
    third_hits = len(_THIRD_PERSON_RE.findall(normalized_text))
    narrative_hits = len(_NARRATIVE_CUE_RE.findall(normalized_text))

    signals = {
        "first_person_hits": first_hits,
        "second_person_hits": second_hits,
        "third_person_hits": third_hits,
        "narrative_cues": narrative_hits,
    }

    total = first_hits + second_hits + third_hits
    if total == 0:
        return "observational", signals

    if narrative_hits >= 1 and first_hits >= 2:
        return "narrative", signals

    counts = sorted(
        [("first_person", first_hits), ("second_person", second_hits), ("third_person", third_hits)],
        key=lambda x: x[1],
        reverse=True,
    )
    top_label, top_count = counts[0]
    second_label, second_count = counts[1]

    if top_count >= 2 and second_count >= 2 and second_count >= top_count * 0.65:
        return "mixed", signals
    if top_count >= 2:
        return top_label, signals
    return "observational" if third_hits > 0 else "unknown", signals


def segment_content_structure(
    *,
    normalized_text: str,
    content_format: str,
    transcript_segments: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Segment script into ordered structural sections with optional timestamps."""
    sentences = _split_sentences(normalized_text)
    if not sentences:
        return []

    sections: list[dict[str, Any]] = []
    n = len(sentences)

    def _estimate_time_range(text_fragment: str) -> tuple[float | None, float | None]:
        if not transcript_segments:
            return None, None
        needle = text_fragment[:40].lower().strip()
        if not needle:
            return None, None
        for seg in transcript_segments:
            seg_text = str(seg.get("text") or "").lower()
            if needle[:20] in seg_text or seg_text[:20] in text_fragment.lower():
                start = float(seg.get("start") or 0.0)
                dur = float(seg.get("duration") or 0.0)
                return round(start, 2), round(start + dur, 2)
        return None, None

    def _add_section(sec_type: str, sents: list[str]) -> None:
        body = " ".join(sents).strip()
        if not body:
            return
        start_s, end_s = _estimate_time_range(body)
        entry: dict[str, Any] = {
            "order": len(sections),
            "type": sec_type,
            "text": body,
            "word_count": len(body.split()),
        }
        if start_s is not None:
            entry["start_seconds"] = start_s
            entry["end_seconds"] = end_s
        sections.append(entry)

    # Opening hook (1-2 sentences)
    hook_end = 1 if (content_format == "short_form" or n <= 3) else min(2, n)
    _add_section("hook", sentences[:hook_end])

    # Trailing CTA if present
    cta_start = n
    if n >= 2 and _CTA_CUE_RE.search(sentences[-1]):
        cta_start = n - 1
        if n >= 3 and _CTA_CUE_RE.search(sentences[-2]):
            cta_start = n - 2

    # Intro for long-form
    middle_start = hook_end
    if content_format == "long_form" and cta_start - hook_end >= 4:
        intro_end = min(cta_start, hook_end + 2)
        _add_section("intro", sentences[hook_end:intro_end])
        middle_start = intro_end

    # Classify middle sentences preserving order & multiple sections
    current_type: str | None = None
    current_buf: list[str] = []

    def _flush() -> None:
        nonlocal current_type, current_buf
        if current_buf and current_type:
            _add_section(current_type, current_buf)
        current_type = None
        current_buf = []

    middle = sentences[middle_start:cta_start]
    for idx, sent in enumerate(middle):
        if _NARRATIVE_CUE_RE.search(sent):
            sec_type = "storytelling"
        elif _EXAMPLE_CUE_RE.search(sent):
            sec_type = "example"
        elif _TRANSITION_CUE_RE.search(sent) and len(sent.split()) <= 18:
            sec_type = "transition"
        elif _ARGUMENT_CUE_RE.search(sent):
            sec_type = "argument"
        elif idx == len(middle) - 1 and len(middle) >= 4 and content_format == "long_form":
            sec_type = "conclusion"
        else:
            sec_type = "main_body"

        if current_type == sec_type:
            current_buf.append(sent)
        else:
            _flush()
            current_type = sec_type
            current_buf = [sent]

    _flush()

    if cta_start < n:
        _add_section("cta", sentences[cta_start:])

    return sections


def _extract_repeated_phrases(text: str, *, min_count: int = 2) -> list[str]:
    tokens = re.findall(r"[a-zA-Z']{3,}", text.lower())
    if len(tokens) < 6:
        return []
    trigrams = [" ".join(tokens[i : i + 3]) for i in range(len(tokens) - 2)]
    counts = Counter(trigrams)
    return [phrase for phrase, c in counts.most_common(6) if c >= min_count]


def _deterministic_understanding(
    *,
    normalized_text: str,
    content_format: str,
    content_type: str,
    pov_type: str,
    pov_signals: dict[str, Any],
    sections: list[dict[str, Any]],
    duration_seconds: int | None,
    language: str | None,
) -> dict[str, Any]:
    sentence_style = analyze_sentence_style(normalized_text)
    tone_map = derive_tone_map(normalized_text)
    vocab = extract_vocabulary(normalized_text, top_n=25)
    repeated_phrases = _extract_repeated_phrases(normalized_text)
    paragraphs = [p for p in normalized_text.split("\n") if p.strip()]
    words = normalized_text.split()
    word_count = len(words)

    contractions = len(re.findall(r"\b\w+'\w+\b", normalized_text))
    spoken_markers = len(re.findall(r"\b(honestly|look|listen|here's|so|actually|basically|right)\b", normalized_text.lower()))
    informality = round(min(1.0, (contractions + spoken_markers) / max(1, word_count / 15)), 2)

    avg_sent_len = sentence_style.get("avg_sentence_length", 0)
    complexity = "concise" if avg_sent_len <= 13 else ("dense" if avg_sent_len >= 22 else "moderate")

    section_types = [s["type"] for s in sections]
    confidence = 0.72 if word_count >= 120 else (0.55 if word_count >= 35 else 0.35)

    return {
        "processing_version": PROCESSING_VERSION,
        "extraction_method": "deterministic",
        "confidence": confidence,
        "classification": {
            "content_format": content_format,
            "content_type": content_type,
            "pov_type": pov_type,
            "pov_signals": pov_signals,
            "duration_seconds": duration_seconds,
            "language": language,
            "word_count": word_count,
        },
        "sections": sections,
        "writing_identity": {
            "vocabulary": vocab[:15],
            "avg_sentence_length": avg_sent_len,
            "short_sentence_ratio": sentence_style.get("short_sentence_ratio", 0.0),
            "long_sentence_ratio": sentence_style.get("long_sentence_ratio", 0.0),
            "paragraph_count": len(paragraphs),
            "language_complexity": complexity,
            "repeated_phrases": repeated_phrases,
        },
        "speaking_identity": {
            "conversational_score": tone_map.get("Conversational", 0.0),
            "informality_index": informality,
            "question_frequency": sentence_style.get("question_frequency", 0.0),
            "exclamation_frequency": sentence_style.get("exclamation_frequency", 0.0),
            "spoken_transition_count": section_types.count("transition"),
        },
        "communication_identity": {
            "tone_map": tone_map,
            "dominant_tones": [t for t, _ in sorted(tone_map.items(), key=lambda x: x[1], reverse=True)[:3]],
            "directness": "high" if tone_map.get("Bold", 0) >= 0.5 or sentence_style.get("short_sentence_ratio", 0) >= 0.6 else "balanced",
            "opinion_strength": "strong" if tone_map.get("Bold", 0) >= 0.5 else "moderate",
        },
        "content_structure": {
            "section_sequence": section_types,
            "has_hook": "hook" in section_types,
            "has_storytelling": "storytelling" in section_types,
            "has_examples": "example" in section_types,
            "has_cta": "cta" in section_types,
            "example_count": section_types.count("example"),
        },
        "creative_identity": {
            "topics": vocab[:6],
            "pov_type": pov_type,
            "content_format": content_format,
            "content_type": content_type,
        },
    }


async def _try_llm_understanding(
    *,
    normalized_text: str,
    content_format: str,
    pov_type: str,
) -> LlmContentUnderstandingSchema | None:
    """Optional structured LLM extraction when a non-mock provider is active."""
    settings = get_settings()
    if settings.ai_provider.lower() == "mock":
        return None

    try:
        from app.services.ai_service import AIService
        ai = AIService()
        provider, provider_name = ai._get_active_provider()
        if not provider:
            return None

        prompt = (
            "Analyze this single creator script/transcript and return JSON only.\n"
            f"Observed format={content_format}, observed pov={pov_type}.\n"
            f"Text:\n{normalized_text[:3500]}\n\n"
            "Return valid JSON:\n"
            '{\n'
            '  "content_type": "reel|short|long_video|carousel|thread|article|podcast|script|unknown",\n'
            '  "pov_type": "first_person|second_person|third_person|narrative|observational|mixed|unknown",\n'
            '  "tone_traits": ["string"],\n'
            '  "topics": ["string"],\n'
            '  "hook_style": "string",\n'
            '  "speaking_vs_writing": "spoken|written|hybrid",\n'
            '  "sections": [{"section_type": "hook|intro|main_body|argument|example|storytelling|transition|conclusion|cta", "text": "short excerpt"}]\n'
            '}\n'
        )
        model = settings.strategist_model or "gpt-4o-mini"
        resp = await provider.generate(
            model=model,
            prompt=prompt,
            system="You analyze creator content structure accurately. Output valid JSON only.",
            json_mode=True,
            max_tokens=900,
        )
        if not resp or resp.provider.endswith("_mock") or resp.provider.endswith("_fallback"):
            return None
        parsed = json.loads(resp.text)
        return LlmContentUnderstandingSchema.model_validate(parsed)
    except Exception as exc:
        logger.debug("Optional LLM content understanding skipped/fallback: %s", exc)
        return None


class ContentUnderstandingService:
    """Runs classification, segmentation, and identity signal extraction per content item."""

    async def analyze_content(
        self,
        *,
        raw_text: str,
        source_type: str,
        url_format: str | None = None,
        duration_seconds: int | None = None,
        language: str | None = None,
        title: str | None = None,
        transcript_segments: list[dict[str, Any]] | None = None,
        use_llm: bool = True,
    ) -> dict[str, Any]:
        normalized = normalize_content_text(raw_text)
        content_format, content_type = classify_content_format_and_type(
            normalized_text=normalized,
            source_type=source_type,
            url_format=url_format,
            duration_seconds=duration_seconds,
            title=title,
        )
        pov_type, pov_signals = classify_pov(normalized)
        sections = segment_content_structure(
            normalized_text=normalized,
            content_format=content_format,
            transcript_segments=transcript_segments,
        )

        understanding = _deterministic_understanding(
            normalized_text=normalized,
            content_format=content_format,
            content_type=content_type,
            pov_type=pov_type,
            pov_signals=pov_signals,
            sections=sections,
            duration_seconds=duration_seconds,
            language=language,
        )

        if use_llm and len(normalized.split()) >= 15:
            llm_out = await _try_llm_understanding(
                normalized_text=normalized,
                content_format=content_format,
                pov_type=pov_type,
            )
            if llm_out is not None:
                understanding["extraction_method"] = "hybrid_llm"
                understanding["confidence"] = min(0.92, round(understanding["confidence"] + 0.15, 2))
                if llm_out.topics:
                    understanding["creative_identity"]["topics"] = llm_out.topics[:8]
                if llm_out.tone_traits:
                    understanding["communication_identity"]["llm_tone_traits"] = llm_out.tone_traits[:6]
                if llm_out.hook_style:
                    understanding["content_structure"]["llm_hook_style"] = llm_out.hook_style
                if llm_out.speaking_vs_writing:
                    understanding["speaking_identity"]["mode"] = llm_out.speaking_vs_writing
                if llm_out.content_type != "unknown" and content_type == "unknown":
                    understanding["classification"]["content_type"] = llm_out.content_type
                if llm_out.pov_type != "unknown" and pov_type == "unknown":
                    understanding["classification"]["pov_type"] = llm_out.pov_type

        return {
            "normalized_text": normalized,
            "content_format": understanding["classification"]["content_format"],
            "content_type": understanding["classification"]["content_type"],
            "pov_type": understanding["classification"]["pov_type"],
            "understanding_json": understanding,
            "processing_version": PROCESSING_VERSION,
        }

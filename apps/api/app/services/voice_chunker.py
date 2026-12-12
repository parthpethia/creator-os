"""Intelligent content chunker for the Voice Clone pipeline.

Splits raw creator script text into typed structural segments:
  • hook   — opening attention-grabber (first 1-3 sentences, ≤50 words)
  • body   — core instructional/story content
  • cta    — closing call-to-action (last 1-2 sentences with action keywords)
  • vocabulary — creator-specific domain words (frequency-aware, stopword-filtered)

Also derives tone_map and sentence_style analysis from the raw text.
"""

from __future__ import annotations

import math
import re
from collections import Counter

from app.schemas.voice import VoiceChunk


# ---------------------------------------------------------------------------
# Stopwords + platform filler — stripped from vocabulary extraction
# ---------------------------------------------------------------------------

_ENGLISH_STOPWORDS: frozenset[str] = frozenset(
    "a about above after again against all am an and any are aren't as at be "
    "because been before being below between both but by can can't cannot could "
    "couldn't did didn't do does doesn't doing don't down during each few for "
    "from further get got had hadn't has hasn't have haven't having he he'd he'll "
    "he's her here here's hers herself him himself his how how's i i'd i'll i'm "
    "i've if in into is isn't it it's its itself just let's me more most mustn't "
    "my myself no nor not of off on once only or other ought our ours ourselves "
    "out over own really same shan't she she'd she'll she's should shouldn't so "
    "some such than that that's the their theirs them themselves then there "
    "there's these they they'd they'll they're they've this those through to too "
    "under until up upon us very was wasn't we we'd we'll we're we've were "
    "weren't what what's when when's where where's which while who who's whom "
    "why why's will with won't would wouldn't you you'd you'll you're you've "
    "your yours yourself yourselves also already always another anything "
    "anywhere back been being even every everything everyone everywhere first "
    "go going gone good great had has have here however if into just know like "
    "look make many might much need new next now old one only other our people "
    "really right said see she should show since something still take tell "
    "their them then there things think this time two use want way well what "
    "when which who will with work would year".split()
)

# Generic creator/platform filler words — not distinctive to any voice.
_PLATFORM_FILLER: frozenset[str] = frozenset(
    "subscribe content creator video upload channel post comment like share "
    "follow notification bell algorithm platform social media views watch "
    "click link bio description below audience followers subscribers "
    "instagram youtube tiktok twitter linkedin facebook thumbnail podcast "
    "episode stream live reel story stories shorts trending viral "
    "hashtag engagement impressions analytics dashboard".split()
)

_ALL_EXCLUDED: frozenset[str] = _ENGLISH_STOPWORDS | _PLATFORM_FILLER


# ---------------------------------------------------------------------------
# Sentence splitting
# ---------------------------------------------------------------------------

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def _split_sentences(text: str) -> list[str]:
    """Split text into sentences. Handles common abbreviations gracefully."""
    raw = _SENTENCE_SPLIT_RE.split(text.strip())
    return [s.strip() for s in raw if s.strip()]


# ---------------------------------------------------------------------------
# Hook detection
# ---------------------------------------------------------------------------

_HOOK_SIGNALS = re.compile(
    r"\b(most creators|nobody|you['']re doing|stop doing|the truth|here['']s why|"
    r"imagine|what if|did you know|the secret|the real reason|"
    r"if you|why most|the biggest mistake|unpopular opinion)\b",
    re.IGNORECASE,
)


def _extract_hook(sentences: list[str]) -> tuple[str, int]:
    """Extract hook from opening sentences.

    Returns (hook_text, sentence_count_consumed).
    Heuristic: take first 1-3 sentences up to ~50 words, biased toward
    sentences that contain hook signal patterns.
    """
    if not sentences:
        return "", 0

    hook_parts: list[str] = []
    word_count = 0
    consumed = 0

    for i, sent in enumerate(sentences[:3]):
        words_in = len(sent.split())
        if word_count + words_in > 60 and i > 0:
            break
        hook_parts.append(sent)
        word_count += words_in
        consumed = i + 1
        # If we have a solid hook (signal match + enough words), stop.
        if _HOOK_SIGNALS.search(sent) and word_count >= 10:
            break

    return " ".join(hook_parts), consumed


# ---------------------------------------------------------------------------
# CTA detection
# ---------------------------------------------------------------------------

_CTA_KEYWORDS = re.compile(
    r"\b(comment|save this|save|try this|download|template|follow for|subscribe|"
    r"share this|drop a|reply|dm me|link in|grab the|sign up|join|"
    r"let me know|tag someone|repost)\b",
    re.IGNORECASE,
)


def _extract_cta(sentences: list[str]) -> tuple[str, int]:
    """Extract CTA from trailing sentences.

    Returns (cta_text, sentence_count_consumed_from_end).
    """
    if not sentences:
        return "", 0

    cta_parts: list[str] = []
    consumed = 0

    # Check last 2 sentences.
    for sent in reversed(sentences[-2:]):
        if _CTA_KEYWORDS.search(sent):
            cta_parts.insert(0, sent)
            consumed += 1
        else:
            break

    # Fallback: if no keyword match, take last sentence anyway.
    if not cta_parts and sentences:
        cta_parts = [sentences[-1]]
        consumed = 1

    return " ".join(cta_parts), consumed


# ---------------------------------------------------------------------------
# Vocabulary extraction (frequency-aware, quality-filtered)
# ---------------------------------------------------------------------------

_WORD_RE = re.compile(r"\b[a-zA-Z]{3,}\b")


def extract_vocabulary(
    text: str,
    *,
    min_word_length: int = 4,
    min_frequency: int = 1,
    top_n: int = 40,
) -> list[str]:
    """Extract creator-specific vocabulary from text.

    Filters out English stopwords and generic platform filler.
    Returns words sorted by frequency (descending), capped at top_n.
    """
    words = _WORD_RE.findall(text.lower())
    filtered = [
        w for w in words
        if len(w) >= min_word_length and w not in _ALL_EXCLUDED
    ]
    counts = Counter(filtered)
    qualified = [
        (word, freq) for word, freq in counts.items()
        if freq >= min_frequency
    ]
    qualified.sort(key=lambda x: x[1], reverse=True)
    return [word for word, _ in qualified[:top_n]]


# ---------------------------------------------------------------------------
# Tone map derivation
# ---------------------------------------------------------------------------

_TONE_SIGNALS: dict[str, list[str]] = {
    "Educational": ["how to", "framework", "step", "lesson", "learn", "teach", "guide", "explain"],
    "Bold": ["must", "stop", "never", "truth", "brutal", "wrong", "mistake", "fail"],
    "Analytical": ["because", "data", "metric", "system", "strategy", "process", "method", "optimize"],
    "Conversational": ["you", "let's", "here's", "imagine", "we", "honestly", "look", "listen"],
    "Narrative": ["story", "when i", "once", "remember", "experience", "journey", "back when", "years ago"],
    "Motivational": ["believe", "transform", "unlock", "achieve", "power", "potential", "dream", "success"],
}


def derive_tone_map(text: str) -> dict[str, float]:
    """Score tone categories from text. Returns {tone_name: normalized_score}.

    Scores are normalized to [0, 1] range relative to the strongest signal.
    """
    lower = text.lower()
    raw_scores: dict[str, int] = {}
    for tone, keywords in _TONE_SIGNALS.items():
        raw_scores[tone] = sum(lower.count(kw) for kw in keywords)

    max_score = max(raw_scores.values()) if raw_scores else 1
    if max_score == 0:
        return {"Educational": 0.5, "Conversational": 0.5}

    return {
        tone: round(score / max_score, 2)
        for tone, score in raw_scores.items()
        if score > 0
    }


# ---------------------------------------------------------------------------
# Sentence style analysis
# ---------------------------------------------------------------------------


def analyze_sentence_style(text: str) -> dict:
    """Derive sentence style metrics from raw text.

    Returns JSONB-compatible dict with:
      - avg_sentence_length (words)
      - short_sentence_ratio (≤12 words)
      - long_sentence_ratio (≥24 words)
      - question_frequency (fraction of sentences that are questions)
      - exclamation_frequency
    """
    sentences = _split_sentences(text)
    if not sentences:
        return {
            "avg_sentence_length": 0,
            "short_sentence_ratio": 0.0,
            "long_sentence_ratio": 0.0,
            "question_frequency": 0.0,
            "exclamation_frequency": 0.0,
        }

    lengths = [len(s.split()) for s in sentences]
    total = len(sentences)

    return {
        "avg_sentence_length": round(sum(lengths) / total, 1),
        "short_sentence_ratio": round(sum(1 for l in lengths if l <= 12) / total, 2),
        "long_sentence_ratio": round(sum(1 for l in lengths if l >= 24) / total, 2),
        "question_frequency": round(sum(1 for s in sentences if s.rstrip().endswith("?")) / total, 2),
        "exclamation_frequency": round(sum(1 for s in sentences if s.rstrip().endswith("!")) / total, 2),
    }


# ---------------------------------------------------------------------------
# Main chunking function
# ---------------------------------------------------------------------------


def chunk_script(
    text: str,
    *,
    script_index: int = 0,
    sections: list[dict] | None = None,
    content_format: str = "unknown",
    language: str | None = None,
) -> list[VoiceChunk]:
    """Chunk a single script into meaningful typed segments.

    When structured ``sections`` from ContentUnderstandingService are provided,
    maps them into meaningful creator-style chunks (hook, explanation,
    storytelling, example, cta, vocabulary) while keeping backward-compatible
    sentence chunking when ``sections`` is omitted.
    """
    text = text.strip()
    if not text:
        return []

    chunks: list[VoiceChunk] = []
    position = 0

    if sections:
        section_type_map = {
            "hook": "hook",
            "intro": "explanation",
            "main_body": "body",
            "argument": "explanation",
            "example": "example",
            "storytelling": "storytelling",
            "transition": "conversational",
            "conclusion": "explanation",
            "cta": "cta",
        }
        for sec in sections:
            sec_text = str(sec.get("text") or "").strip()
            if not sec_text:
                continue
            raw_type = str(sec.get("type") or "main_body")
            chunk_type = section_type_map.get(raw_type, "body")
            chunks.append(VoiceChunk(
                text=sec_text,
                chunk_type=chunk_type,
                token_count=len(sec_text.split()),
                metadata={
                    "original_script_excerpt": sec_text[:300],
                    "chunk_position": position,
                    "script_index": script_index,
                    "section_type": raw_type,
                    "content_format": content_format,
                    "language": language,
                    "start_seconds": sec.get("start_seconds"),
                    "end_seconds": sec.get("end_seconds"),
                },
            ))
            position += 1
    else:
        sentences = _split_sentences(text)
        if not sentences:
            return []

        hook_text, hook_consumed = _extract_hook(sentences)
        cta_text, cta_consumed = _extract_cta(sentences)

        body_start = hook_consumed
        body_end = len(sentences) - cta_consumed
        if body_end <= body_start:
            body_sentences = sentences[hook_consumed:]
            cta_text = ""
            cta_consumed = 0
        else:
            body_sentences = sentences[body_start:body_end]
        body_text = " ".join(body_sentences)

        if hook_text:
            chunks.append(VoiceChunk(
                text=hook_text,
                chunk_type="hook",
                token_count=len(hook_text.split()),
                metadata={
                    "original_script_excerpt": hook_text[:300],
                    "chunk_position": position,
                    "script_index": script_index,
                    "content_format": content_format,
                    "language": language,
                },
            ))
            position += 1

        if body_text:
            chunks.append(VoiceChunk(
                text=body_text,
                chunk_type="body",
                token_count=len(body_text.split()),
                metadata={
                    "original_script_excerpt": body_text[:300],
                    "chunk_position": position,
                    "script_index": script_index,
                    "content_format": content_format,
                    "language": language,
                },
            ))
            position += 1

        if cta_text:
            chunks.append(VoiceChunk(
                text=cta_text,
                chunk_type="cta",
                token_count=len(cta_text.split()),
                metadata={
                    "original_script_excerpt": cta_text[:300],
                    "chunk_position": position,
                    "script_index": script_index,
                    "content_format": content_format,
                    "language": language,
                },
            ))
            position += 1

    # --- Vocabulary chunk (text representation of top words) ---
    vocab_words = extract_vocabulary(text, top_n=30)
    if vocab_words:
        vocab_text = " ".join(vocab_words)
        chunks.append(VoiceChunk(
            text=vocab_text,
            chunk_type="vocabulary",
            token_count=len(vocab_words),
            metadata={
                "original_script_excerpt": text[:300],
                "chunk_position": position,
                "script_index": script_index,
                "vocabulary_words": vocab_words,
                "content_format": content_format,
                "language": language,
            },
        ))

    return chunks


_SECTION_TO_CHUNK_TYPE: dict[str, str] = {
    "hook": "hook",
    "intro": "explanation",
    "main_body": "explanation",
    "argument": "explanation",
    "example": "example",
    "storytelling": "storytelling",
    "transition": "conversational",
    "conclusion": "explanation",
    "cta": "cta",
}


def chunk_understood_content(
    text: str,
    *,
    sections: list[dict] | None = None,
    content_format: str = "unknown",
    language: str | None = None,
    script_index: int = 0,
) -> list[VoiceChunk]:
    """Create meaningful voice chunks from segmented sections (or fallback to chunk_script)."""
    clean = (text or "").strip()
    if not clean:
        return []

    if not sections:
        chunks = chunk_script(clean, script_index=script_index)
        for ch in chunks:
            ch.metadata["content_format"] = content_format
            if language:
                ch.metadata["language"] = language
        return chunks

    chunks: list[VoiceChunk] = []
    position = 0
    for sec in sections:
        sec_text = str(sec.get("text") or "").strip()
        if not sec_text:
            continue
        sec_type = str(sec.get("type") or "main_body")
        chunk_type = _SECTION_TO_CHUNK_TYPE.get(sec_type, "body")
        chunks.append(
            VoiceChunk(
                text=sec_text,
                chunk_type=chunk_type,
                token_count=len(sec_text.split()),
                metadata={
                    "original_script_excerpt": sec_text[:300],
                    "chunk_position": position,
                    "script_index": script_index,
                    "section_type": sec_type,
                    "content_format": content_format,
                    "language": language,
                },
            )
        )
        position += 1

    vocab_words = extract_vocabulary(clean, top_n=30)
    if vocab_words:
        vocab_text = " ".join(vocab_words)
        chunks.append(
            VoiceChunk(
                text=vocab_text,
                chunk_type="vocabulary",
                token_count=len(vocab_words),
                metadata={
                    "original_script_excerpt": clean[:300],
                    "chunk_position": position,
                    "script_index": script_index,
                    "vocabulary_words": vocab_words,
                    "content_format": content_format,
                    "language": language,
                },
            )
        )

    return chunks

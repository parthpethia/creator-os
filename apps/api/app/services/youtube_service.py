"""YouTube URL normalization, transcript extraction (v1.x + v0.6 compatible), and safe metadata."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qs, quote, urlparse

import httpx

logger = logging.getLogger(__name__)

_ALLOWED_YOUTUBE_HOSTS: frozenset[str] = frozenset({
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
})

_VIDEO_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{11}$")


class YouTubeIngestionError(Exception):
    """Structured YouTube extraction error distinguishing permanent vs transient failures."""

    def __init__(self, message: str, *, retryable: bool = False, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.retryable = retryable
        self.status_code = status_code


@dataclass
class ParsedYouTubeUrl:
    video_id: str
    canonical_url: str
    source_url: str
    url_format: str  # watch | shorts | short_url | embed | video_id


@dataclass
class YouTubeTranscriptResult:
    video_id: str
    canonical_url: str
    url_format: str
    title: str | None
    author_name: str | None
    language: str | None
    is_generated: bool | None
    duration_seconds: int | None
    segments: list[dict[str, Any]] = field(default_factory=list)
    raw_text: str = ""


def parse_youtube_url(url_or_id: str) -> ParsedYouTubeUrl:
    """Validate and normalize a YouTube URL or 11-character video ID."""
    cleaned = (url_or_id or "").strip()
    if not cleaned:
        raise YouTubeIngestionError("YouTube URL is empty.", retryable=False, status_code=400)

    if _VIDEO_ID_RE.match(cleaned):
        return ParsedYouTubeUrl(
            video_id=cleaned,
            canonical_url=f"https://www.youtube.com/watch?v={cleaned}",
            source_url=f"https://www.youtube.com/watch?v={cleaned}",
            url_format="video_id",
        )

    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https"):
        raise YouTubeIngestionError(
            "Invalid YouTube URL scheme. Only http/https YouTube links are supported.",
            retryable=False,
            status_code=400,
        )

    host = (parsed.hostname or "").lower()
    if host not in _ALLOWED_YOUTUBE_HOSTS:
        raise YouTubeIngestionError(
            "Unsupported domain. Only youtube.com and youtu.be URLs are allowed.",
            retryable=False,
            status_code=400,
        )

    video_id: str | None = None
    url_format = "watch"

    if host == "youtu.be":
        candidate = parsed.path.strip("/").split("/")[0] if parsed.path else ""
        if _VIDEO_ID_RE.match(candidate):
            video_id = candidate
            url_format = "short_url"
    else:
        path = parsed.path or ""
        if "/shorts/" in path:
            candidate = path.split("/shorts/", 1)[1].split("/")[0]
            if _VIDEO_ID_RE.match(candidate):
                video_id = candidate
                url_format = "shorts"
        elif "/embed/" in path:
            candidate = path.split("/embed/", 1)[1].split("/")[0]
            if _VIDEO_ID_RE.match(candidate):
                video_id = candidate
                url_format = "embed"
        else:
            query = parse_qs(parsed.query)
            v_vals = query.get("v") or []
            if v_vals and _VIDEO_ID_RE.match(v_vals[0]):
                video_id = v_vals[0]
                url_format = "watch"

    if not video_id:
        raise YouTubeIngestionError(
            "Invalid YouTube URL format. Provide a valid watch, Shorts, embed, or youtu.be link.",
            retryable=False,
            status_code=400,
        )

    return ParsedYouTubeUrl(
        video_id=video_id,
        canonical_url=f"https://www.youtube.com/watch?v={video_id}",
        source_url=cleaned,
        url_format=url_format,
    )


def _extract_snippet_fields(item: Any) -> dict[str, Any] | None:
    """Normalize both v1.x FetchedTranscriptSnippet objects and v0.6.x dicts."""
    if isinstance(item, dict):
        text = str(item.get("text") or "").strip()
        start = float(item.get("start") or 0.0)
        duration = float(item.get("duration") or 0.0)
    else:
        text = str(getattr(item, "text", "") or "").strip()
        start = float(getattr(item, "start", 0.0) or 0.0)
        duration = float(getattr(item, "duration", 0.0) or 0.0)

    if not text:
        return None

    return {
        "start": round(start, 3),
        "duration": round(duration, 3),
        "text": text,
    }


def fetch_transcript_sync(video_id: str, languages: tuple[str, ...] = ("en", "en-US", "en-GB")) -> tuple[list[dict[str, Any]], str | None, bool | None]:
    """Version-compatible adapter around youtube-transcript-api (v1.x and v0.6.x)."""
    from youtube_transcript_api import YouTubeTranscriptApi

    api_cls = YouTubeTranscriptApi
    raw_items: Any = None
    language_code: str | None = None
    is_generated: bool | None = None

    if hasattr(api_cls, "fetch") and callable(getattr(api_cls, "fetch")):
        api = api_cls()
        fetched = None
        try:
            fetched = api.fetch(video_id, languages=languages)
        except Exception as primary_exc:
            # If requested English languages aren't present, try listing available transcripts
            # and fetching the first available transcript before giving up.
            exc_name = type(primary_exc).__name__
            if exc_name in ("NoTranscriptFound",) and hasattr(api, "list"):
                try:
                    transcript_list = api.list(video_id)
                    first_transcript = next(iter(transcript_list), None)
                    if first_transcript is not None:
                        fetched = first_transcript.fetch()
                    else:
                        raise primary_exc
                except Exception:
                    raise primary_exc
            else:
                raise primary_exc

        language_code = getattr(fetched, "language_code", None) or getattr(fetched, "language", None)
        is_generated = getattr(fetched, "is_generated", None)
        if hasattr(fetched, "to_raw_data"):
            raw_items = fetched.to_raw_data()
        elif hasattr(fetched, "snippets"):
            raw_items = fetched.snippets
        else:
            raw_items = list(fetched)
    elif hasattr(api_cls, "get_transcript"):
        raw_items = api_cls.get_transcript(video_id, languages=list(languages))
        language_code = languages[0] if languages else None
    else:
        raise YouTubeIngestionError(
            "Installed youtube-transcript-api version does not expose fetch() or get_transcript().",
            retryable=False,
            status_code=500,
        )

    segments: list[dict[str, Any]] = []
    for item in raw_items or []:
        normalized = _extract_snippet_fields(item)
        if normalized:
            segments.append(normalized)

    return segments, language_code, is_generated


async def fetch_youtube_oembed_metadata(canonical_url: str) -> tuple[str | None, str | None]:
    """Safely fetch public YouTube title/author via oEmbed (SSRF-safe, non-fatal)."""
    parsed = parse_youtube_url(canonical_url)
    safe_target = f"https://www.youtube.com/watch?v={parsed.video_id}"
    oembed_url = f"https://www.youtube.com/oembed?url={quote(safe_target, safe='')}&format=json"

    try:
        async with httpx.AsyncClient(timeout=4.0, follow_redirects=False) as client:
            resp = await client.get(oembed_url)
            if resp.status_code == 200:
                data = resp.json()
                title = data.get("title")
                author = data.get("author_name")
                return (
                    str(title).strip() if title else None,
                    str(author).strip() if author else None,
                )
    except Exception as exc:
        logger.debug("Non-fatal YouTube oEmbed metadata fetch skipped for %s: %s", parsed.video_id, exc)

    return None, None


def _classify_youtube_exception(exc: Exception) -> YouTubeIngestionError:
    if isinstance(exc, YouTubeIngestionError):
        return exc

    name = type(exc).__name__
    msg = str(exc) or name
    lower = msg.lower()

    permanent_names = {
        "TranscriptsDisabled",
        "NoTranscriptFound",
        "VideoUnavailable",
        "InvalidVideoId",
        "VideoUnplayable",
        "AgeRestricted",
        "NoTranscriptAvailable",
        "NotTranslatable",
    }
    transient_names = {
        "TooManyRequests",
        "RequestBlocked",
        "IpBlocked",
        "YouTubeRequestFailed",
        "TimeoutException",
        "ConnectError",
        "ReadTimeout",
    }

    if name in permanent_names or any(
        token in lower for token in ("disabled", "no transcript", "unavailable", "invalid video")
    ):
        return YouTubeIngestionError(
            f"Transcript unavailable for this YouTube video ({msg}). Ensure closed captions exist.",
            retryable=False,
            status_code=400,
        )

    if name in transient_names or any(
        token in lower for token in ("429", "timed out", "timeout", "temporarily", "connection", "blocked")
    ):
        return YouTubeIngestionError(
            f"Temporary error fetching YouTube transcript: {msg}",
            retryable=True,
            status_code=503,
        )

    return YouTubeIngestionError(
        f"Could not retrieve transcript from YouTube video: {msg}",
        retryable=True,
        status_code=502,
    )


async def extract_youtube_content(url: str) -> YouTubeTranscriptResult:
    """Full YouTube extraction: URL validation, transcript segments, duration, and title metadata."""
    parsed = parse_youtube_url(url)

    try:
        segments, language, is_generated = fetch_transcript_sync(parsed.video_id)
    except Exception as exc:
        raise _classify_youtube_exception(exc) from exc

    if not segments:
        raise YouTubeIngestionError(
            "YouTube video returned an empty transcript.",
            retryable=False,
            status_code=400,
        )

    raw_text = " ".join(seg["text"] for seg in segments).strip()
    if not raw_text:
        raise YouTubeIngestionError(
            "YouTube video transcript contained no readable text.",
            retryable=False,
            status_code=400,
        )

    last_end = max((seg["start"] + seg["duration"]) for seg in segments)
    duration_seconds = int(round(last_end)) if last_end > 0 else None

    title, author_name = await fetch_youtube_oembed_metadata(parsed.canonical_url)

    return YouTubeTranscriptResult(
        video_id=parsed.video_id,
        canonical_url=parsed.canonical_url,
        url_format=parsed.url_format,
        title=title,
        author_name=author_name,
        language=language,
        is_generated=is_generated,
        duration_seconds=duration_seconds,
        segments=segments,
        raw_text=raw_text,
    )

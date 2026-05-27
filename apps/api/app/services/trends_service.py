"""Trend Intelligence ingestion service.

Sprint 7 — Phase 1: Live Trend Intelligence Foundation.

Design principles:
  - Each source fetcher is isolated — one source failure never crashes the pipeline.
  - Structured logging for every ingestion lifecycle event.
  - Scoring is based on real engagement indicators, not hardcoded values.
  - Partial ingestion is always preferred over total failure.
  - No sensitive data (auth tokens, API keys) is logged.

Supported sources:
  - Google Trends (via RSS feed of daily search trends)
  - Reddit (via public JSON API — no auth required)
  - RSS (via configurable feed URLs for niche-specific content)

Scoring dimensions:
  - recency: how fresh the signal is (exponential decay)
  - engagement: upvotes, comments, search volume (source-dependent)
  - momentum: rate of engagement growth
  - niche_relevance: keyword matching against creator's niche
"""

from __future__ import annotations

import asyncio
import logging
import math
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote_plus

import httpx

from app.repos.trends_repo import TrendsRepository
from app.schemas.trends import (
    SourceHealthOut,
    TrendHealthOut,
    TrendRefreshResponse,
    TrendSignalOut,
)

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────────────────────────────────────

_HTTP_TIMEOUT = 15.0  # seconds per source request
_MAX_RETRIES = 2
_RETRY_DELAY = 1.0  # seconds between retries

# Default RSS feeds for content creator trends
_DEFAULT_RSS_FEEDS: list[dict[str, str]] = [
    {
        "url": "https://trends.google.com/trending/rss?geo=US",
        "source": "google_trends",
        "niche": "general",
    },
]

# Reddit subreddits to scan for creator trends
_REDDIT_SUBREDDITS = [
    "NewTubers",
    "youtubers",
    "content_marketing",
    "socialmedia",
    "Entrepreneur",
]


# ─────────────────────────────────────────────────────────────────────────────
# Scoring helpers
# ─────────────────────────────────────────────────────────────────────────────


def _recency_score(timestamp: datetime, half_life_hours: float = 24.0) -> float:
    """Exponential decay score based on how recent the signal is.

    Returns a value in [0, 1] where 1.0 = just now, 0.5 = half_life_hours ago.
    """
    now = datetime.now(timezone.utc)
    age_hours = max((now - timestamp).total_seconds() / 3600, 0)
    return math.exp(-0.693 * age_hours / half_life_hours)


def _engagement_score(
    upvotes: int = 0,
    comments: int = 0,
    search_volume: int = 0,
) -> float:
    """Normalize engagement indicators into a [0, 1] score.

    Uses logarithmic scaling to prevent outliers from dominating.
    """
    raw = upvotes + (comments * 3) + (search_volume * 0.1)
    if raw <= 0:
        return 0.0
    # Log-scale normalization: ~0.5 at 100, ~0.75 at 1000, ~1.0 at 10000+
    return min(math.log10(raw + 1) / 4.0, 1.0)


def _niche_relevance(
    topic: str,
    description: str | None,
    niche: str | None,
) -> float:
    """Simple keyword-based niche relevance score.

    Returns 1.0 for direct match, 0.5 for partial match, 0.3 for no match.
    A real implementation would use embeddings or semantic matching.
    """
    if not niche:
        return 0.3  # No niche specified — assign baseline

    niche_lower = niche.lower()
    text = f"{topic} {description or ''}".lower()

    if niche_lower in text:
        return 1.0
    # Check for partial overlap (any word from niche appears in text)
    niche_words = set(niche_lower.split())
    text_words = set(text.split())
    overlap = niche_words & text_words
    if overlap:
        return 0.5 + (0.3 * len(overlap) / len(niche_words))
    return 0.3


def _compute_trend_score(
    recency: float,
    engagement: float,
    relevance: float,
) -> float:
    """Weighted composite trend score in [0, 100].

    Weights: recency 30%, engagement 40%, relevance 30%.
    """
    return round((recency * 30 + engagement * 40 + relevance * 30), 2)


# ─────────────────────────────────────────────────────────────────────────────
# HTTP client helpers
# ─────────────────────────────────────────────────────────────────────────────


async def _fetch_with_retry(
    client: httpx.AsyncClient,
    url: str,
    *,
    max_retries: int = _MAX_RETRIES,
    retry_delay: float = _RETRY_DELAY,
) -> httpx.Response:
    """Fetch a URL with retry logic and structured logging."""
    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            response = await client.get(url)
            response.raise_for_status()
            return response
        except (httpx.HTTPStatusError, httpx.RequestError, httpx.TimeoutException) as exc:
            last_exc = exc
            logger.warning(
                "HTTP fetch attempt %d/%d failed for URL (source): %s — %s",
                attempt,
                max_retries,
                type(exc).__name__,
                str(exc)[:200],
            )
            if attempt < max_retries:
                await asyncio.sleep(retry_delay * attempt)

    raise last_exc or RuntimeError(f"Failed to fetch after {max_retries} retries")


# ─────────────────────────────────────────────────────────────────────────────
# Source fetchers
# ─────────────────────────────────────────────────────────────────────────────


async def fetch_google_trends(
    client: httpx.AsyncClient,
    niche: str | None = None,
) -> list[dict[str, Any]]:
    """Fetch Google Trends daily trending searches via RSS.

    Uses the public Google Trends RSS endpoint — no API key needed.
    """
    signals: list[dict[str, Any]] = []
    url = "https://trends.google.com/trending/rss?geo=US"

    try:
        response = await _fetch_with_retry(client, url)
        root = ET.fromstring(response.text)

        # RSS items are under <channel><item>
        ns = {"ht": "https://trends.google.com/trending/rss"}
        for item in root.findall(".//item"):
            title = item.findtext("title", "").strip()
            link = item.findtext("link", "").strip()
            description = item.findtext("description", "").strip()
            pub_date_str = item.findtext("pubDate", "")

            # Parse approximate traffic from ht:approx_traffic
            traffic_str = item.findtext("ht:approx_traffic", "0", ns)
            traffic = 0
            if traffic_str:
                # Format: "200,000+" → 200000
                cleaned = traffic_str.replace(",", "").replace("+", "").strip()
                try:
                    traffic = int(cleaned)
                except ValueError:
                    traffic = 0

            # Parse pubDate
            fetched = datetime.now(timezone.utc)
            if pub_date_str:
                try:
                    from email.utils import parsedate_to_datetime
                    fetched = parsedate_to_datetime(pub_date_str).replace(
                        tzinfo=timezone.utc
                    )
                except Exception:
                    pass

            recency = _recency_score(fetched)
            engagement = _engagement_score(search_volume=traffic)
            relevance = _niche_relevance(title, description, niche)
            trend_score = _compute_trend_score(recency, engagement, relevance)

            signals.append({
                "source": "google_trends",
                "topic": title[:500],
                "description": (description or "")[:1000],
                "url": link[:2000] if link else None,
                "trend_score": trend_score,
                "momentum_score": round(recency * engagement * 100, 2),
                "niche": niche,
                "fetched_at": fetched.isoformat(),
                "expires_at": (fetched + timedelta(hours=48)).isoformat(),
                "metadata": {
                    "approx_traffic": traffic,
                    "geo": "US",
                },
            })

        logger.info(
            "trend_fetch_completed source=google_trends signals=%d",
            len(signals),
        )
    except Exception as exc:
        logger.error(
            "trend_fetch_failed source=google_trends error=%s",
            str(exc)[:200],
        )
        raise

    return signals


async def fetch_reddit_trends(
    client: httpx.AsyncClient,
    niche: str | None = None,
    subreddits: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Fetch trending posts from creator-relevant subreddits.

    Uses Reddit's public JSON API (no auth required, respects rate limits).
    """
    subs = subreddits or _REDDIT_SUBREDDITS
    signals: list[dict[str, Any]] = []

    for subreddit in subs:
        try:
            url = f"https://www.reddit.com/r/{subreddit}/hot.json?limit=10"
            response = await _fetch_with_retry(client, url)
            data = response.json()

            posts = data.get("data", {}).get("children", [])
            for post_wrapper in posts:
                post = post_wrapper.get("data", {})
                if post.get("stickied"):
                    continue  # Skip stickied/mod posts

                title = post.get("title", "")
                post_url = post.get("url", "")
                selftext = post.get("selftext", "")[:500]
                ups = post.get("ups", 0)
                num_comments = post.get("num_comments", 0)
                created_utc = post.get("created_utc", 0)

                fetched = datetime.fromtimestamp(created_utc, tz=timezone.utc) if created_utc else datetime.now(timezone.utc)
                recency = _recency_score(fetched, half_life_hours=48.0)
                engagement = _engagement_score(upvotes=ups, comments=num_comments)
                relevance = _niche_relevance(title, selftext, niche)
                trend_score = _compute_trend_score(recency, engagement, relevance)

                signals.append({
                    "source": "reddit",
                    "topic": title[:500],
                    "description": selftext[:1000] if selftext else None,
                    "url": f"https://reddit.com{post.get('permalink', '')}"[:2000],
                    "trend_score": trend_score,
                    "momentum_score": round(recency * engagement * 100, 2),
                    "niche": niche,
                    "fetched_at": fetched.isoformat(),
                    "expires_at": (fetched + timedelta(hours=72)).isoformat(),
                    "metadata": {
                        "subreddit": subreddit,
                        "upvotes": ups,
                        "num_comments": num_comments,
                        "upvote_ratio": post.get("upvote_ratio", 0),
                    },
                })

            logger.info(
                "trend_fetch_completed source=reddit subreddit=%s signals=%d",
                subreddit,
                len([s for s in signals if s.get("metadata", {}).get("subreddit") == subreddit]),
            )
        except Exception as exc:
            logger.warning(
                "trend_fetch_failed source=reddit subreddit=%s error=%s",
                subreddit,
                str(exc)[:200],
            )
            # Continue to next subreddit — partial ingestion
            continue

    return signals


async def fetch_rss_trends(
    client: httpx.AsyncClient,
    feeds: list[dict[str, str]] | None = None,
    niche: str | None = None,
) -> list[dict[str, Any]]:
    """Fetch trends from configurable RSS feeds.

    Each feed dict should have: url, source (defaults to 'rss'), niche.
    """
    feed_list = feeds or _DEFAULT_RSS_FEEDS
    signals: list[dict[str, Any]] = []

    for feed_config in feed_list:
        feed_url = feed_config.get("url", "")
        feed_source = feed_config.get("source", "rss")
        feed_niche = niche or feed_config.get("niche")

        try:
            response = await _fetch_with_retry(client, feed_url)
            root = ET.fromstring(response.text)

            # Support both RSS 2.0 (<item>) and Atom (<entry>)
            items = root.findall(".//item") or root.findall(
                ".//{http://www.w3.org/2005/Atom}entry"
            )

            for item in items[:20]:  # Cap per-feed to 20 items
                title = (
                    item.findtext("title", "")
                    or item.findtext("{http://www.w3.org/2005/Atom}title", "")
                ).strip()
                link = (
                    item.findtext("link", "")
                    or (item.find("{http://www.w3.org/2005/Atom}link") or {}).get("href", "")
                ).strip()
                description = (
                    item.findtext("description", "")
                    or item.findtext("{http://www.w3.org/2005/Atom}summary", "")
                ).strip()
                pub_date_str = (
                    item.findtext("pubDate", "")
                    or item.findtext("{http://www.w3.org/2005/Atom}updated", "")
                )

                fetched = datetime.now(timezone.utc)
                if pub_date_str:
                    try:
                        from email.utils import parsedate_to_datetime
                        fetched = parsedate_to_datetime(pub_date_str).replace(
                            tzinfo=timezone.utc
                        )
                    except Exception:
                        try:
                            fetched = datetime.fromisoformat(
                                pub_date_str.replace("Z", "+00:00")
                            )
                        except Exception:
                            pass

                recency = _recency_score(fetched, half_life_hours=72.0)
                relevance = _niche_relevance(title, description, feed_niche)
                # RSS feeds don't have engagement metrics — score conservatively
                trend_score = _compute_trend_score(recency, 0.3, relevance)

                signals.append({
                    "source": feed_source,
                    "topic": title[:500],
                    "description": (description or "")[:1000],
                    "url": link[:2000] if link else None,
                    "trend_score": trend_score,
                    "momentum_score": round(recency * 30, 2),
                    "niche": feed_niche,
                    "fetched_at": fetched.isoformat(),
                    "expires_at": (fetched + timedelta(hours=96)).isoformat(),
                    "metadata": {
                        "feed_url": feed_url[:500],
                    },
                })

            logger.info(
                "trend_fetch_completed source=%s feed=%s signals=%d",
                feed_source,
                feed_url[:80],
                len(signals),
            )
        except Exception as exc:
            logger.warning(
                "trend_fetch_failed source=%s feed=%s error=%s",
                feed_source,
                feed_url[:80],
                str(exc)[:200],
            )
            continue

    return signals


# ─────────────────────────────────────────────────────────────────────────────
# Service orchestrator
# ─────────────────────────────────────────────────────────────────────────────


class TrendsService:
    """Orchestrates trend ingestion from multiple sources."""

    def __init__(self, trends_repo: TrendsRepository) -> None:
        self.repo = trends_repo

    async def ingest_all_sources(
        self,
        niche: str | None = None,
    ) -> TrendRefreshResponse:
        """Run ingestion across all configured sources.

        Each source is fetched independently — one failure does not
        block the others. Returns a summary with honest status.
        """
        sources_attempted: list[str] = []
        sources_succeeded: list[str] = []
        sources_failed: list[str] = []
        errors: list[str] = []
        total_ingested = 0

        fetchers = [
            ("google_trends", fetch_google_trends),
            ("reddit", fetch_reddit_trends),
            ("rss", fetch_rss_trends),
        ]

        async with httpx.AsyncClient(
            timeout=httpx.Timeout(_HTTP_TIMEOUT),
            follow_redirects=True,
            headers={
                "User-Agent": "CreatorOS/1.0 (Trend Intelligence)",
                "Accept": "application/json, application/xml, text/xml, */*",
            },
        ) as client:
            for source_name, fetcher_fn in fetchers:
                sources_attempted.append(source_name)
                run_id: str | None = None

                try:
                    # Log ingestion start
                    logger.info("trend_ingestion_started source=%s", source_name)
                    run_id = await self.repo.create_ingestion_run(source_name)

                    # Fetch signals
                    if source_name == "reddit":
                        signals = await fetcher_fn(client, niche=niche)
                    elif source_name == "rss":
                        signals = await fetcher_fn(client, niche=niche)
                    else:
                        signals = await fetcher_fn(client, niche=niche)

                    # Persist
                    count = await self.repo.upsert_signals(signals)
                    total_ingested += count

                    # Mark run as successful
                    await self.repo.complete_ingestion_run(
                        run_id, success=True, signals_ingested=count
                    )
                    sources_succeeded.append(source_name)

                    logger.info(
                        "trend_ingestion_completed source=%s signals_ingested=%d",
                        source_name,
                        count,
                    )

                except Exception as exc:
                    sources_failed.append(source_name)
                    error_msg = f"{source_name}: {type(exc).__name__}: {str(exc)[:150]}"
                    errors.append(error_msg)

                    logger.error(
                        "trend_ingestion_failed source=%s error=%s",
                        source_name,
                        str(exc)[:200],
                    )

                    if run_id:
                        await self.repo.complete_ingestion_run(
                            run_id,
                            success=False,
                            error_message=str(exc)[:500],
                        )

        # Determine overall status
        if not sources_succeeded:
            status = "failed"
        elif sources_failed:
            status = "partial"
        else:
            status = "completed"

        return TrendRefreshResponse(
            status=status,
            sources_attempted=sources_attempted,
            sources_succeeded=sources_succeeded,
            sources_failed=sources_failed,
            total_signals_ingested=total_ingested,
            errors=errors,
        )

    async def get_trends(
        self,
        limit: int = 20,
        niche: str | None = None,
        source: str | None = None,
    ) -> list[TrendSignalOut]:
        """Retrieve latest trends with optional filtering."""
        rows = await self.repo.get_latest(limit=limit, niche=niche, source=source)
        return [TrendSignalOut(**row) for row in rows]

    async def get_health(self) -> TrendHealthOut:
        """Compute health status of the trend pipeline."""
        active_count = await self.repo.count_active()
        freshest = await self.repo.get_freshest_signal_time()
        runs = await self.repo.get_latest_runs_by_source()

        # Determine overall status
        if active_count == 0:
            status = "no_data"
        elif freshest:
            age_hours = (
                datetime.now(timezone.utc) - freshest
            ).total_seconds() / 3600
            if age_hours < 6:
                status = "healthy"
            elif age_hours < 24:
                status = "degraded"
            else:
                status = "stale"
        else:
            status = "no_data"

        sources = []
        for run in runs:
            last_run_at = None
            if run.get("started_at"):
                try:
                    last_run_at = datetime.fromisoformat(run["started_at"])
                except Exception:
                    pass

            sources.append(
                SourceHealthOut(
                    source=run.get("source", "unknown"),
                    last_run_at=last_run_at,
                    last_success=run.get("success"),
                    last_error=run.get("error_message"),
                    signals_last_ingested=run.get("signals_ingested", 0),
                )
            )

        return TrendHealthOut(
            status=status,
            total_active_signals=active_count,
            freshest_signal_at=freshest,
            sources=sources,
        )

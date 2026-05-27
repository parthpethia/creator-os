"""Trend-to-Creator Intelligence Matching service.

Sprint 7 — Phase 2: Personalized Creator Opportunity Engine.

Core principle: Trend discovery is global. Opportunity ranking is creator-specific.

Scoring dimensions:
  1. Niche overlap — trend topic vs creator content pillars
  2. Tone compatibility — trend style vs creator tone
  3. Hook-style compatibility — trend framing vs creator hook patterns
  4. Audience intent alignment — trend audience vs creator audience persona
  5. Format fit — trend type vs creator strengths
  6. Historical resonance — past performance patterns
  7. Saturation risk — high saturation = lower opportunity
"""

from __future__ import annotations

import logging
import math
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.repos.creator_profiles_repo import CreatorProfilesRepository
from app.repos.audience_personas_repo import AudiencePersonasRepository
from app.repos.trends_repo import TrendsRepository
from app.repos.trend_matching_repo import TrendMatchingRepository
from app.schemas.dna import CreatorProfileOut
from app.schemas.audience import AudiencePersonaOut
from app.schemas.trend_matching import (
    TrendMatchExplanationOut,
    TrendMatchOut,
    TrendMatchRefreshResponse,
)

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Content format mapping
# ─────────────────────────────────────────────────────────────────────────────

_FORMAT_AFFINITY: dict[str, list[str]] = {
    "short-form": ["Bold", "Conversational"],
    "long-form": ["Educational", "Analytical"],
    "carousel": ["Educational", "Analytical"],
    "thread": ["Conversational", "Analytical"],
}


# ─────────────────────────────────────────────────────────────────────────────
# Scoring helpers
# ─────────────────────────────────────────────────────────────────────────────


def _word_overlap_score(words_a: set[str], words_b: set[str]) -> float:
    """Jaccard-like overlap in [0, 1]."""
    if not words_a or not words_b:
        return 0.0
    intersection = words_a & words_b
    union = words_a | words_b
    return len(intersection) / len(union) if union else 0.0


def _tokenize(text: str) -> set[str]:
    """Lowercase tokenization, filtering short noise words."""
    return {w for w in text.lower().split() if len(w) > 2}


class TrendMatchingService:
    """Matches live trends against Creator DNA, audience, and strategy."""

    def __init__(
        self,
        trends_repo: TrendsRepository,
        trend_matching_repo: TrendMatchingRepository,
        creator_profiles_repo: CreatorProfilesRepository,
        audience_personas_repo: AudiencePersonasRepository,
    ) -> None:
        self.trends_repo = trends_repo
        self.matching_repo = trend_matching_repo
        self.profiles_repo = creator_profiles_repo
        self.audience_repo = audience_personas_repo

    # ─────────────────────────────────────────────────────────────────────
    # Public API
    # ─────────────────────────────────────────────────────────────────────

    async def refresh_matches(self, user_id: UUID) -> TrendMatchRefreshResponse:
        """Recompute trend-creator matching for a specific user."""
        errors: list[str] = []
        warnings: list[str] = []

        # 1. Load creator data
        profile = await self.profiles_repo.get_by_user(user_id)
        audience = await self.audience_repo.get_default(user_id)

        creator_data_available = profile is not None
        audience_data_available = audience is not None

        if not creator_data_available:
            warnings.append("No Creator DNA profile — matching will have low confidence")
            logger.warning(
                "trend_matching_low_data user=%s reason=missing_creator_profile", user_id
            )

        # 2. Load active trends
        try:
            trend_rows = await self.trends_repo.get_latest(limit=50)
        except Exception as exc:
            logger.error("trend_matching_failed user=%s error=%s", user_id, exc)
            return TrendMatchRefreshResponse(
                status="failed",
                errors=[f"Failed to load trends: {type(exc).__name__}"],
            )

        if not trend_rows:
            logger.info("trend_matching_completed user=%s status=no_data", user_id)
            return TrendMatchRefreshResponse(
                status="no_data",
                confidence_summary="No trends available for matching",
            )

        # 3. Score each trend
        matches_to_persist: list[dict[str, Any]] = []
        skipped = 0

        for trend in trend_rows:
            try:
                fit = self.analyze_creator_trend_fit(
                    trend=trend, profile=profile, audience=audience
                )

                # Filter out very weak fits (opportunity < 15)
                if fit["opportunity_score"] < 15.0:
                    skipped += 1
                    continue

                matches_to_persist.append(fit)
            except Exception as exc:
                logger.warning(
                    "trend_matching_signal_error trend=%s error=%s",
                    trend.get("id", "?"),
                    exc,
                )
                errors.append(f"Signal {trend.get('topic', '?')[:50]}: {exc}")

        # 4. Persist
        persisted = 0
        if matches_to_persist:
            try:
                # Clean stale matches first
                active_trend_ids = [t["id"] for t in trend_rows if t.get("id")]
                await self.matching_repo.delete_stale_matches(user_id, active_trend_ids)

                persisted = await self.matching_repo.upsert_matches(
                    user_id, matches_to_persist
                )
            except Exception as exc:
                logger.error("trend_matching_persist_failed user=%s error=%s", user_id, exc)
                errors.append(f"Persistence error: {type(exc).__name__}")

        # 5. Determine confidence summary
        if not creator_data_available:
            confidence = "Low — no Creator DNA available. Run DNA analysis first."
        elif not audience_data_available:
            confidence = "Medium — Creator DNA available but no audience persona."
        elif profile and profile.confidence_score < 60:
            confidence = "Medium — Creator DNA confidence is below threshold. Upload more scripts."
        else:
            confidence = "High — full creator intelligence available."

        status = "completed" if not errors else "partial" if persisted > 0 else "failed"

        logger.info(
            "trend_matching_completed user=%s status=%s matches=%d skipped=%d trends=%d",
            user_id, status, persisted, skipped, len(trend_rows),
        )

        return TrendMatchRefreshResponse(
            status=status,
            matches_generated=persisted,
            matches_skipped_low_fit=skipped,
            trends_evaluated=len(trend_rows),
            creator_data_available=creator_data_available,
            audience_data_available=audience_data_available,
            confidence_summary=confidence,
            errors=errors,
        )

    async def get_matches(
        self, user_id: UUID, limit: int = 20
    ) -> list[TrendMatchOut]:
        """Retrieve personalized ranked opportunities for a creator."""
        rows = await self.matching_repo.get_matches_for_user(user_id, limit=limit)
        if not rows:
            return []

        # Enrich with trend metadata
        enriched: list[TrendMatchOut] = []
        for row in rows:
            trend_data = await self._get_trend_metadata(row.get("trend_signal_id"))
            enriched.append(
                TrendMatchOut(
                    id=row["id"],
                    user_id=row["user_id"],
                    trend_signal_id=row["trend_signal_id"],
                    creator_profile_id=row.get("creator_profile_id"),
                    relevance_score=row.get("relevance_score", 0),
                    opportunity_score=row.get("opportunity_score", 0),
                    saturation_score=row.get("saturation_score", 0),
                    dna_alignment_score=row.get("dna_alignment_score", 0),
                    audience_alignment_score=row.get("audience_alignment_score", 0),
                    strategic_reason=row.get("strategic_reason", ""),
                    recommended_content_format=row.get("recommended_content_format", ""),
                    confidence_level=row.get("confidence_level", "low"),
                    trend_topic=trend_data.get("topic", ""),
                    trend_source=trend_data.get("source", ""),
                    trend_score=trend_data.get("trend_score", 0),
                    trend_url=trend_data.get("url"),
                    trend_fetched_at=trend_data.get("fetched_at"),
                    match_metadata=row.get("match_metadata", {}),
                    created_at=row.get("created_at"),
                    updated_at=row.get("updated_at"),
                )
            )
        return enriched

    async def get_explanation(
        self, match_id: str, user_id: UUID
    ) -> TrendMatchExplanationOut | None:
        """Generate a detailed explanation for a specific match."""
        row = await self.matching_repo.get_match_by_id(match_id, user_id)
        if not row:
            return None

        trend_data = await self._get_trend_metadata(row.get("trend_signal_id"))
        metadata = row.get("match_metadata", {}) or {}

        return TrendMatchExplanationOut(
            match_id=row["id"],
            trend_topic=trend_data.get("topic", ""),
            trend_source=trend_data.get("source", ""),
            relevance_score=row.get("relevance_score", 0),
            opportunity_score=row.get("opportunity_score", 0),
            saturation_score=row.get("saturation_score", 0),
            dna_alignment_score=row.get("dna_alignment_score", 0),
            audience_alignment_score=row.get("audience_alignment_score", 0),
            strategic_reason=row.get("strategic_reason", ""),
            recommended_content_format=row.get("recommended_content_format", ""),
            confidence_level=row.get("confidence_level", "low"),
            niche_overlap_explanation=metadata.get("niche_explanation", ""),
            tone_compatibility_explanation=metadata.get("tone_explanation", ""),
            hook_alignment_explanation=metadata.get("hook_explanation", ""),
            audience_fit_explanation=metadata.get("audience_explanation", ""),
            format_rationale=metadata.get("format_explanation", ""),
            saturation_warning=metadata.get("saturation_warning", ""),
            insufficient_data_warnings=metadata.get("data_warnings", []),
        )

    # ─────────────────────────────────────────────────────────────────────
    # Core matching logic
    # ─────────────────────────────────────────────────────────────────────

    def analyze_creator_trend_fit(
        self,
        trend: dict[str, Any],
        profile: CreatorProfileOut | None,
        audience: AudiencePersonaOut | None,
    ) -> dict[str, Any]:
        """Score a single trend against creator intelligence. Returns a match dict."""
        data_warnings: list[str] = []
        topic = trend.get("topic", "")
        description = trend.get("description", "") or ""
        trend_text = f"{topic} {description}"

        # --- 1. DNA Alignment ---
        dna_score, niche_expl, tone_expl, hook_expl = self.calculate_dna_alignment(
            trend_text, profile, data_warnings
        )

        # --- 2. Audience Alignment ---
        audience_score, audience_expl = self.calculate_audience_alignment(
            trend_text, audience, data_warnings
        )

        # --- 3. Saturation Risk ---
        saturation, sat_warning = self.calculate_saturation_risk(trend)

        # --- 4. Best Content Format ---
        best_format, format_expl = self.determine_best_content_format(
            trend, profile
        )

        # --- 5. Composite Scoring ---
        # Weights: DNA 35%, Audience 25%, Trend quality 20%, Saturation penalty 20%
        trend_quality = min(trend.get("trend_score", 0) / 100.0, 1.0)
        saturation_penalty = 1.0 - (saturation / 100.0)

        relevance = round(
            (dna_score * 0.5 + audience_score * 0.3 + trend_quality * 20) * 1.0, 2
        )
        relevance = min(relevance, 100.0)

        opportunity = round(
            (dna_score * 0.35 + audience_score * 0.25 + trend_quality * 20 + saturation_penalty * 20),
            2,
        )
        opportunity = min(opportunity, 100.0)

        # --- 6. Strategic Reason ---
        reason = self._build_strategic_reason(
            dna_score, audience_score, saturation, trend, profile
        )

        # --- 7. Confidence Level ---
        if not profile:
            confidence = "low"
        elif not audience and (profile.confidence_score or 0) < 60:
            confidence = "low"
        elif not audience or (profile.confidence_score or 0) < 70:
            confidence = "medium"
        else:
            confidence = "high"

        return {
            "user_id": "",  # Set by repo
            "trend_signal_id": trend["id"],
            "creator_profile_id": str(profile.id) if profile else None,
            "relevance_score": relevance,
            "opportunity_score": opportunity,
            "saturation_score": saturation,
            "dna_alignment_score": dna_score,
            "audience_alignment_score": audience_score,
            "strategic_reason": reason,
            "recommended_content_format": best_format,
            "confidence_level": confidence,
            "match_metadata": {
                "niche_explanation": niche_expl,
                "tone_explanation": tone_expl,
                "hook_explanation": hook_expl,
                "audience_explanation": audience_expl,
                "format_explanation": format_expl,
                "saturation_warning": sat_warning,
                "data_warnings": data_warnings,
            },
        }

    def calculate_dna_alignment(
        self,
        trend_text: str,
        profile: CreatorProfileOut | None,
        data_warnings: list[str],
    ) -> tuple[float, str, str, str]:
        """Score DNA alignment: niche overlap + tone + hook compatibility.

        Returns (score, niche_explanation, tone_explanation, hook_explanation).
        """
        if not profile:
            data_warnings.append("No Creator DNA profile available")
            return (
                10.0,
                "Cannot evaluate niche overlap — no DNA profile",
                "Cannot evaluate tone — no DNA profile",
                "Cannot evaluate hooks — no DNA profile",
            )

        trend_tokens = _tokenize(trend_text)

        # Niche overlap: content pillars vs trend
        pillar_tokens: set[str] = set()
        for pillar in (profile.content_pillars or []):
            pillar_tokens |= _tokenize(pillar)
        niche_score = _word_overlap_score(pillar_tokens, trend_tokens)
        niche_expl = (
            f"Content pillar overlap: {round(niche_score * 100)}%. "
            f"Pillars: {', '.join(profile.content_pillars[:3])}"
            if profile.content_pillars
            else "No content pillars defined"
        )

        # Tone compatibility
        tone_tokens = _tokenize(profile.tone or "")
        tone_overlap = _word_overlap_score(tone_tokens, trend_tokens)
        tone_score = min(tone_overlap * 1.5, 1.0)  # Boost for tone matches
        tone_expl = f"Creator tone: {profile.tone}. Overlap: {round(tone_score * 100)}%"

        # Hook compatibility
        hook_tokens: set[str] = set()
        for pattern in (profile.hook_style_patterns or []):
            hook_tokens |= _tokenize(pattern)
        hook_score = _word_overlap_score(hook_tokens, trend_tokens)
        hook_expl = (
            f"Hook patterns: {', '.join(profile.hook_style_patterns[:3])}. "
            f"Alignment: {round(hook_score * 100)}%"
            if profile.hook_style_patterns
            else "No hook patterns defined"
        )

        # Composite DNA score (0-100)
        composite = round((niche_score * 50 + tone_score * 25 + hook_score * 25), 2)
        # Boost if confidence is high
        if (profile.confidence_score or 0) >= 70:
            composite = min(composite * 1.15, 100.0)

        return (composite, niche_expl, tone_expl, hook_expl)

    def calculate_audience_alignment(
        self,
        trend_text: str,
        audience: AudiencePersonaOut | None,
        data_warnings: list[str],
    ) -> tuple[float, str]:
        """Score audience alignment: pain points, aspirations, resonance themes.

        Returns (score, explanation).
        """
        if not audience:
            data_warnings.append("No audience persona available")
            return (10.0, "Cannot evaluate audience fit — no audience persona")

        trend_tokens = _tokenize(trend_text)

        # Pain point overlap
        pain_tokens: set[str] = set()
        for pp in (audience.pain_points or []):
            pain_tokens |= _tokenize(pp)
        pain_score = _word_overlap_score(pain_tokens, trend_tokens)

        # Aspiration overlap
        aspiration_tokens: set[str] = set()
        for asp in (audience.aspiration_themes or []):
            aspiration_tokens |= _tokenize(asp)
        aspiration_score = _word_overlap_score(aspiration_tokens, trend_tokens)

        # Resonance themes overlap
        resonance_tokens: set[str] = set()
        for theme in (audience.resonance_themes or []):
            resonance_tokens |= _tokenize(theme)
        resonance_score = _word_overlap_score(resonance_tokens, trend_tokens)

        composite = round(
            (pain_score * 35 + aspiration_score * 35 + resonance_score * 30), 2
        )

        # Audience confidence adjustment
        aud_confidence = audience.confidence_score or 0
        if aud_confidence < 40:
            composite = composite * 0.7
            data_warnings.append(f"Audience confidence low ({aud_confidence}%)")

        explanation = (
            f"Pain point match: {round(pain_score * 100)}%, "
            f"Aspiration match: {round(aspiration_score * 100)}%, "
            f"Resonance: {round(resonance_score * 100)}%"
        )

        return (min(composite, 100.0), explanation)

    def calculate_saturation_risk(
        self, trend: dict[str, Any]
    ) -> tuple[float, str]:
        """Estimate saturation risk based on trend metadata.

        Returns (saturation_score 0-100, warning_text).
        High saturation = more creators are covering it = lower opportunity.
        """
        metadata = trend.get("metadata", {}) or {}
        momentum = trend.get("momentum_score", 0)
        trend_score = trend.get("trend_score", 0)

        # Heuristic: very high trend scores with high momentum = saturated
        saturation = 0.0

        if trend_score > 80:
            saturation += 30
        elif trend_score > 60:
            saturation += 15

        if momentum > 70:
            saturation += 25
        elif momentum > 40:
            saturation += 10

        # Reddit upvotes as proxy for coverage
        upvotes = metadata.get("upvotes", 0)
        if isinstance(upvotes, (int, float)) and upvotes > 5000:
            saturation += 20
        elif isinstance(upvotes, (int, float)) and upvotes > 1000:
            saturation += 10

        # Google Trends traffic as proxy
        traffic = metadata.get("approx_traffic", 0)
        if isinstance(traffic, (int, float)) and traffic > 500000:
            saturation += 25
        elif isinstance(traffic, (int, float)) and traffic > 100000:
            saturation += 15

        saturation = min(saturation, 100.0)

        if saturation >= 70:
            warning = "High saturation — many creators are covering this. Differentiation needed."
        elif saturation >= 40:
            warning = "Moderate saturation — early mover advantage still possible."
        else:
            warning = "Low saturation — strong opportunity for early positioning."

        return (round(saturation, 2), warning)

    def determine_best_content_format(
        self,
        trend: dict[str, Any],
        profile: CreatorProfileOut | None,
    ) -> tuple[str, str]:
        """Recommend the best content format for this trend-creator pair.

        Returns (format, explanation).
        """
        if not profile:
            return ("short-form", "Default recommendation — no creator profile available")

        tone = (profile.tone or "").lower()
        source = trend.get("source", "")

        # Score each format
        format_scores: dict[str, float] = {
            "short-form": 0.0,
            "long-form": 0.0,
            "carousel": 0.0,
            "thread": 0.0,
        }

        # Tone affinity
        for fmt, affinities in _FORMAT_AFFINITY.items():
            for aff in affinities:
                if aff.lower() in tone:
                    format_scores[fmt] += 30

        # Source affinity
        if source == "reddit":
            format_scores["thread"] += 15
            format_scores["long-form"] += 10
        elif source == "google_trends":
            format_scores["short-form"] += 20
        elif source in ("rss", "youtube"):
            format_scores["long-form"] += 15
            format_scores["carousel"] += 10

        # Pacing affinity
        pacing = (profile.pacing or "").lower()
        if "fast" in pacing:
            format_scores["short-form"] += 15
        if "depth" in pacing or "structured" in pacing:
            format_scores["long-form"] += 15
            format_scores["carousel"] += 10

        best = max(format_scores, key=format_scores.get)  # type: ignore[arg-type]
        explanation = (
            f"Recommended {best} based on {profile.tone} tone, "
            f"{source} source, and {profile.pacing} pacing style"
        )

        return (best, explanation)

    # ─────────────────────────────────────────────────────────────────────
    # Private helpers
    # ─────────────────────────────────────────────────────────────────────

    def _build_strategic_reason(
        self,
        dna_score: float,
        audience_score: float,
        saturation: float,
        trend: dict[str, Any],
        profile: CreatorProfileOut | None,
    ) -> str:
        """Build a human-readable strategic reason."""
        parts: list[str] = []

        if dna_score >= 40:
            parts.append("Strong alignment with your Creator DNA")
        elif dna_score >= 20:
            parts.append("Moderate alignment with your content style")
        else:
            parts.append("Weak alignment with your current style — stretch opportunity")

        if audience_score >= 30:
            parts.append("resonates with your audience profile")

        if saturation >= 70:
            parts.append("but high saturation requires strong differentiation")
        elif saturation <= 30:
            parts.append("with low competition — early mover advantage")

        topic = trend.get("topic", "this trend")[:60]
        if profile and profile.content_pillars:
            pillars = ", ".join(profile.content_pillars[:2])
            parts.append(f"connecting '{topic}' to your pillars ({pillars})")

        return ". ".join(parts) + "."

    async def _get_trend_metadata(
        self, trend_signal_id: str | None
    ) -> dict[str, Any]:
        """Fetch trend signal data for enrichment."""
        if not trend_signal_id:
            return {}
        try:
            response = (
                self.trends_repo.db.client.table("trend_signals")
                .select("topic, source, trend_score, url, fetched_at")
                .eq("id", trend_signal_id)
                .limit(1)
                .execute()
            )
            if response.data:
                return response.data[0]
        except Exception as exc:
            logger.warning("Failed to fetch trend metadata %s: %s", trend_signal_id, exc)
        return {}

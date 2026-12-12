"""Audience Persona Engine — deterministic audience inference (Sprint 5).

Synthesizes signals from uploaded scripts, Creator DNA, and Brand Voice
to infer who the creator's audience is and what resonates most.

Key design rules:
  • No LLM dependency — pure deterministic keyword/pattern analysis.
  • No demographic assumptions (age, gender) — focus on messaging intelligence.
  • Prioritizes: pain points, motivation, authority, curiosity, aspiration.
  • Future model-upgradable: swap any analyzer for an LLM call later.
  • Confidence < 50% → "insufficient data" state to protect creator trust.
"""

from __future__ import annotations

import re
from collections import Counter
from uuid import UUID

from fastapi import HTTPException, status

from app.repos.audience_personas_repo import AudiencePersonasRepository
from app.repos.brand_voice_repo import BrandVoiceRepository
from app.repos.creator_profiles_repo import CreatorProfilesRepository
from app.repos.scripts_repo import ScriptsRepository
from app.repos.usage_logs_repo import UsageLogsRepository
from app.schemas.audience import AudiencePersonaOut, AudienceResonanceContext
from app.schemas.dna import CreatorProfileOut
from app.schemas.scripts import UploadedScriptOut
from app.schemas.voice import BrandVoiceOut


# ---------------------------------------------------------------------------
# Signal dictionaries — deterministic, explainable, upgradable
# ---------------------------------------------------------------------------

_SOPHISTICATION_SIGNALS: dict[str, list[str]] = {
    "beginner": [
        "simple", "easy", "basic", "beginner", "start", "first time",
        "how do i", "what is", "getting started", "newbie", "help me",
        "confused", "overwhelm", "step by step", "explain",
    ],
    "advanced": [
        "framework", "systems thinking", "leverage", "compound",
        "strategic", "optimize", "scale", "infrastructure", "flywheel",
        "asymmetric", "arbitrage", "portfolio", "moat", "positioning",
        "first principles", "mental model", "second-order", "meta",
    ],
}

_EMOTIONAL_DRIVER_SIGNALS: dict[str, list[str]] = {
    "Clarity": [
        "understand", "clear", "explain", "framework", "structure",
        "organize", "system", "method", "roadmap", "blueprint",
    ],
    "Confidence": [
        "trust", "believe", "prove", "authority", "expert",
        "credibility", "bold", "decisive", "certainty", "conviction",
    ],
    "Transformation": [
        "transform", "change", "evolve", "upgrade", "level up",
        "unlock", "breakthrough", "shift", "pivot", "reinvent",
    ],
    "Belonging": [
        "community", "together", "join", "tribe", "movement",
        "shared", "collective", "network", "connect", "support",
    ],
    "Curiosity": [
        "discover", "explore", "hidden", "secret", "unknown",
        "surprising", "counterintuitive", "unexpected", "myth", "truth",
    ],
    "Ambition": [
        "achieve", "goal", "success", "win", "dominate",
        "outperform", "growth", "scale", "momentum", "compound",
    ],
}

_PAIN_POINT_SIGNALS: dict[str, list[str]] = {
    "No clear system or framework": [
        "no system", "no framework", "no process", "don't know where",
        "random", "scattered", "inconsistent", "chaotic", "no plan",
    ],
    "Struggling to grow audience": [
        "stuck", "plateau", "no growth", "low views", "no engagement",
        "algorithm", "reach", "visibility", "shadow", "suppress",
    ],
    "Overwhelmed by options": [
        "overwhelm", "too many", "which one", "decision fatigue",
        "paralysis", "overthink", "complicated", "confusing",
    ],
    "Lack of confidence in content": [
        "not good enough", "imposter", "doubt", "afraid", "nervous",
        "perfectionism", "compare", "insecure", "hesitat",
    ],
    "Monetization uncertainty": [
        "monetize", "money", "revenue", "income", "charge",
        "pricing", "offer", "product", "sell", "profit",
    ],
    "Consistency and burnout": [
        "burnout", "exhausted", "consistent", "schedule", "keep up",
        "sustainable", "tired", "fatigue", "grind", "hustle",
    ],
}

_ASPIRATION_MAP: dict[str, str] = {
    "Creator strategy": "Build a recognizable creator brand",
    "Audience growth": "Scale reach and influence",
    "Productivity systems": "Master execution and efficiency",
    "Business and monetization": "Turn expertise into revenue",
    "Execution frameworks": "Ship faster with repeatable systems",
    "Mindset and decision making": "Lead with clarity and conviction",
}

_CTA_PSYCHOLOGY_SIGNALS: dict[str, list[str]] = {
    "tactical": [
        "comment", "save this", "try this", "download", "template",
        "checklist", "grab", "steal this", "use this",
    ],
    "authority": [
        "follow for", "subscribe", "next lesson", "i will share",
        "join", "sign up", "learn more", "deep dive",
    ],
    "community": [
        "reply", "dm me", "let me know", "tag someone",
        "share this", "repost", "drop a", "tell me",
    ],
}

_RESONANCE_PATTERN_MAP: dict[str, str] = {
    "Educational": "Framework-driven teaching",
    "Bold": "Contrarian challenges",
    "Analytical": "Data-backed insights",
    "Conversational": "Relatable storytelling",
    "Narrative": "Story-led engagement",
    "Motivational": "Aspirational transformation",
}

_PLATFORM_SIGNALS: dict[str, list[str]] = {
    "youtube": ["youtube", "video", "thumbnail", "watch time", "subscriber"],
    "instagram": ["instagram", "reel", "story", "carousel", "feed"],
    "tiktok": ["tiktok", "duet", "stitch", "fyp", "short-form"],
    "twitter": ["twitter", "tweet", "thread", "x.com", "retweet"],
    "linkedin": ["linkedin", "professional", "b2b", "thought leadership"],
    "newsletter": ["newsletter", "email", "subscriber", "inbox", "issue"],
}


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------


class AudienceEngine:
    """Deterministic audience inference from creator signals.

    Pipeline:
      1. Gather inputs (scripts, DNA profile, brand voice)
      2. Run 8 deterministic analyzers
      3. Compute confidence score
      4. Persist persona + log action
      5. Return enriched response
    """

    def __init__(
        self,
        scripts_repo: ScriptsRepository,
        creator_profiles_repo: CreatorProfilesRepository,
        brand_voice_repo: BrandVoiceRepository,
        audience_personas_repo: AudiencePersonasRepository,
        usage_logs_repo: UsageLogsRepository,
    ) -> None:
        self.scripts_repo = scripts_repo
        self.creator_profiles_repo = creator_profiles_repo
        self.brand_voice_repo = brand_voice_repo
        self.audience_personas_repo = audience_personas_repo
        self.usage_logs_repo = usage_logs_repo

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def analyze(
        self,
        user_id: UUID,
    ) -> tuple[AudiencePersonaOut, int, dict]:
        """Run the full audience analysis pipeline.

        Returns (persona, script_count, input_signals_used).
        """
        # --- 1. Gather all input signals ---
        scripts = await self.scripts_repo.list_by_user(user_id=user_id)
        if not scripts:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Upload scripts before audience analysis.",
            )

        dna = await self.creator_profiles_repo.get_by_user(user_id=user_id)
        voice = await self.brand_voice_repo.get_default(user_id)

        joined_text = self._joined_text(scripts)

        # --- 2. Run deterministic analyzers ---
        sophistication = self.infer_sophistication(joined_text, dna)
        emotional_drivers = self.infer_emotional_drivers(joined_text, dna, voice)
        pain_points = self.infer_pain_points(joined_text, dna)
        aspirations = self.infer_aspiration_themes(dna)
        cta_psychology = self.infer_cta_psychology(joined_text, dna)
        resonance_themes = self.infer_resonance_themes(dna, voice)
        platforms = self.infer_platforms(joined_text)

        # --- 3. Compute confidence ---
        confidence = self.compute_confidence(
            script_count=len(scripts),
            dna=dna,
            voice=voice,
            joined_text=joined_text,
        )

        # --- 4. Derive messaging recommendations ---
        messaging_recs = self.derive_messaging_recommendations(
            sophistication=sophistication,
            emotional_drivers=emotional_drivers,
            pain_points=pain_points,
            cta_psychology=cta_psychology,
            resonance_themes=resonance_themes,
        )

        # --- 5. Build and persist persona ---
        input_signals = {
            "script_count": len(scripts),
            "dna_available": dna is not None,
            "dna_confidence": dna.confidence_score if dna else 0,
            "voice_available": voice is not None,
            "voice_sample_count": voice.sample_count if voice else 0,
            "content_pillars": dna.content_pillars if dna else [],
        }

        existing = await self.audience_personas_repo.get_default(user_id)
        overrides = dict(existing.creator_overrides or {}) if existing else {}

        persona = AudiencePersonaOut(
            user_id=user_id,
            name=existing.name if existing and "name" in overrides else "Primary Audience Hypothesis",
            sophistication_level=(
                existing.sophistication_level if existing and "sophistication_level" in overrides else sophistication
            ),
            emotional_drivers=(
                existing.emotional_drivers if existing and "emotional_drivers" in overrides else emotional_drivers
            ),
            pain_points=(
                existing.pain_points if existing and "pain_points" in overrides else pain_points
            ),
            aspiration_themes=(
                existing.aspiration_themes if existing and "aspiration_themes" in overrides else aspirations
            ),
            cta_psychology=cta_psychology,
            resonance_themes=(
                existing.resonance_themes if existing and "resonance_themes" in overrides else resonance_themes
            ),
            messaging_recommendations=(
                existing.messaging_recommendations
                if existing and "messaging_recommendations" in overrides
                else messaging_recs
            ),
            platforms=existing.platforms if existing and "platforms" in overrides else platforms,
            confidence_score=confidence,
            is_hypothesis=not bool(overrides),
            inference_method="creator_confirmed" if overrides else "deterministic_content_signal",
            creator_overrides=overrides,
        )

        saved = await self.audience_personas_repo.upsert_default(
            user_id=user_id,
            persona=persona,
        )

        # --- 6. Log action ---
        await self.usage_logs_repo.log_action(
            user_id=user_id,
            action="audience_persona_generated",
            resource_type="audience_personas",
            resource_id=saved.id,
            metadata={
                "script_count": len(scripts),
                "confidence_score": confidence,
                "sophistication": sophistication,
                "driver_count": len(emotional_drivers),
                "pain_point_count": len(pain_points),
            },
        )

        return saved, len(scripts), input_signals

    async def get_latest(self, user_id: UUID) -> AudiencePersonaOut | None:
        """Return the current default audience persona for a user."""
        return await self.audience_personas_repo.get_default(user_id)

    def build_resonance_context(
        self,
        persona: AudiencePersonaOut | None,
    ) -> AudienceResonanceContext:
        """Build a lightweight resonance context for script generation."""
        if not persona or persona.confidence_score < 50:
            return AudienceResonanceContext(audience_available=False)

        cta_primary = persona.cta_psychology.get("primary", "")
        cta_rec = {
            "tactical": "Use a specific, actionable CTA (save, comment, try this).",
            "authority": "Close with authority-building language (follow, subscribe, next lesson).",
            "community": "Invite engagement with community-oriented language (reply, DM, share).",
        }.get(cta_primary, "")

        return AudienceResonanceContext(
            sophistication_level=persona.sophistication_level,
            primary_emotional_driver=persona.emotional_drivers[0] if persona.emotional_drivers else "",
            resonance_themes=persona.resonance_themes[:3],
            cta_recommendation=cta_rec,
            audience_confidence=persona.confidence_score,
            audience_available=True,
        )

    # ------------------------------------------------------------------
    # Text helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _script_texts(scripts: list[UploadedScriptOut]) -> list[str]:
        return [s.raw_text.strip() for s in scripts if s.raw_text and s.raw_text.strip()]

    def _joined_text(self, scripts: list[UploadedScriptOut]) -> str:
        return "\n".join(self._script_texts(scripts)).lower()

    # ------------------------------------------------------------------
    # Analyzers — deterministic, keyword-based, model-upgradable
    # ------------------------------------------------------------------

    def infer_sophistication(
        self,
        text: str,
        dna: CreatorProfileOut | None,
    ) -> str:
        """Infer audience sophistication from vocabulary complexity.

        Logic: count beginner vs. advanced signal words. Tie-break
        toward intermediate (safest default).
        """
        beginner_score = sum(text.count(kw) for kw in _SOPHISTICATION_SIGNALS["beginner"])
        advanced_score = sum(text.count(kw) for kw in _SOPHISTICATION_SIGNALS["advanced"])

        # DNA hook style can boost advanced inference.
        if dna and any(
            p in (dna.hook_style or "").lower()
            for p in ["contrarian", "outcome promise"]
        ):
            advanced_score += 3

        # DNA pacing: deliberate depth suggests more advanced audience.
        if dna and "depth" in (dna.pacing or "").lower():
            advanced_score += 2

        if advanced_score > beginner_score + 3:
            return "advanced"
        if beginner_score > advanced_score + 3:
            return "beginner"
        return "intermediate"

    def infer_emotional_drivers(
        self,
        text: str,
        dna: CreatorProfileOut | None,
        voice: BrandVoiceOut | None,
    ) -> list[str]:
        """Infer top emotional drivers from content language.

        Maps tone → driver, boosted by script text signals.
        Returns top 3 drivers sorted by signal strength.
        """
        scores: Counter[str] = Counter()

        # Text-based scoring.
        for driver, keywords in _EMOTIONAL_DRIVER_SIGNALS.items():
            score = sum(text.count(kw) for kw in keywords)
            if score > 0:
                scores[driver] += score

        # Tone-based boost from voice.
        if voice and voice.tone_map:
            tone_driver_map = {
                "Educational": "Clarity",
                "Bold": "Confidence",
                "Analytical": "Clarity",
                "Conversational": "Belonging",
                "Narrative": "Curiosity",
                "Motivational": "Transformation",
            }
            for tone, weight in voice.tone_map.items():
                mapped = tone_driver_map.get(tone)
                if mapped and weight > 0.3:
                    scores[mapped] += int(weight * 5)

        # DNA strategic strengths can boost drivers.
        if dna:
            for strength in dna.strategic_strengths:
                lower = strength.lower()
                if "attention" in lower or "hook" in lower:
                    scores["Curiosity"] += 2
                if "trust" in lower or "structure" in lower:
                    scores["Clarity"] += 2
                if "educational" in lower:
                    scores["Clarity"] += 1

        if not scores:
            return ["Clarity", "Confidence"]

        return [driver for driver, _ in scores.most_common(3)]

    def infer_pain_points(
        self,
        text: str,
        dna: CreatorProfileOut | None,
    ) -> list[str]:
        """Infer audience pain points from problem language in scripts.

        Also sources from DNA opportunity gaps (which reflect what
        the audience isn't getting enough of).
        """
        scores: dict[str, int] = {}

        for pain_point, keywords in _PAIN_POINT_SIGNALS.items():
            score = sum(text.count(kw) for kw in keywords)
            if score > 0:
                scores[pain_point] = score

        # DNA opportunity gaps → implied audience gaps.
        if dna:
            for gap in dna.opportunity_gaps:
                lower = gap.lower()
                if "emotional" in lower or "storytelling" in lower:
                    scores.setdefault("Lack of confidence in content", 0)
                    scores["Lack of confidence in content"] += 2
                if "pattern interrupt" in lower or "retention" in lower:
                    scores.setdefault("Overwhelmed by options", 0)
                    scores["Overwhelmed by options"] += 2

        if not scores:
            return ["No clear system or framework", "Struggling to grow audience"]

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return [point for point, _ in ranked[:4]]

    def infer_aspiration_themes(
        self,
        dna: CreatorProfileOut | None,
    ) -> list[str]:
        """Map content pillars → audience aspirations.

        Content pillars tell us *what* the creator teaches; the audience
        aspires to *master* those domains.
        """
        if not dna or not dna.content_pillars:
            return ["Build a recognizable creator brand", "Scale reach and influence"]

        aspirations: list[str] = []
        for pillar in dna.content_pillars[:4]:
            mapped = _ASPIRATION_MAP.get(pillar)
            if mapped:
                aspirations.append(mapped)

        if not aspirations:
            # Fallback: infer from pillar names directly.
            for pillar in dna.content_pillars[:3]:
                aspirations.append(f"Master {pillar.lower()}")

        return aspirations[:4]

    def infer_cta_psychology(
        self,
        text: str,
        dna: CreatorProfileOut | None,
    ) -> dict:
        """Classify preferred CTA psychology from content patterns.

        Returns {primary, secondary, reasoning}.
        """
        scores: dict[str, int] = {}
        for cta_type, keywords in _CTA_PSYCHOLOGY_SIGNALS.items():
            score = sum(text.count(kw) for kw in keywords)
            if score > 0:
                scores[cta_type] = score

        # Boost from DNA CTA style.
        if dna:
            cta_lower = (dna.cta_style or "").lower()
            if "authority" in cta_lower:
                scores.setdefault("authority", 0)
                scores["authority"] += 5
            if "tactical" in cta_lower or "action" in cta_lower:
                scores.setdefault("tactical", 0)
                scores["tactical"] += 5
            if "soft" in cta_lower or "guidance" in cta_lower:
                scores.setdefault("community", 0)
                scores["community"] += 3

        if not scores:
            return {
                "primary": "tactical",
                "secondary": "authority",
                "reasoning": "Default CTA psychology — tactical actions drive the highest engagement for most audiences.",
            }

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        primary = ranked[0][0]
        secondary = ranked[1][0] if len(ranked) > 1 else ""

        reasoning_map = {
            "tactical": "Your audience responds best to specific, actionable calls-to-action.",
            "authority": "Your audience follows authority signals — use credibility-led CTAs.",
            "community": "Your audience values connection — use engagement-first CTAs.",
        }

        return {
            "primary": primary,
            "secondary": secondary,
            "reasoning": reasoning_map.get(primary, ""),
        }

    def infer_resonance_themes(
        self,
        dna: CreatorProfileOut | None,
        voice: BrandVoiceOut | None,
    ) -> list[str]:
        """Determine what content *types* resonate most with the audience.

        Maps dominant tones → resonance themes.
        """
        themes: list[str] = []

        # Voice tone → resonance theme.
        if voice and voice.tone_map:
            sorted_tones = sorted(voice.tone_map.items(), key=lambda x: x[1], reverse=True)
            for tone_name, weight in sorted_tones[:3]:
                if weight > 0.2:
                    mapped = _RESONANCE_PATTERN_MAP.get(tone_name)
                    if mapped:
                        themes.append(mapped)

        # DNA hook style patterns → resonance boost.
        if dna:
            for pattern in dna.hook_style_patterns[:2]:
                lower = pattern.lower()
                if "contrarian" in lower and "Contrarian challenges" not in themes:
                    themes.append("Contrarian challenges")
                if "narrative" in lower or "story" in lower:
                    if "Story-led engagement" not in themes:
                        themes.append("Story-led engagement")
                if "outcome" in lower and "Aspirational transformation" not in themes:
                    themes.append("Aspirational transformation")

        if not themes:
            themes = ["Framework-driven teaching", "Contrarian challenges"]

        return themes[:4]

    def infer_platforms(self, text: str) -> list[str]:
        """Detect likely audience platforms from content references."""
        scores: dict[str, int] = {}
        for platform, keywords in _PLATFORM_SIGNALS.items():
            score = sum(text.count(kw) for kw in keywords)
            if score > 0:
                scores[platform] = score

        if not scores:
            return ["youtube", "instagram"]

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return [p for p, _ in ranked[:3]]

    def derive_messaging_recommendations(
        self,
        *,
        sophistication: str,
        emotional_drivers: list[str],
        pain_points: list[str],
        cta_psychology: dict,
        resonance_themes: list[str],
    ) -> list[str]:
        """Generate 3-5 actionable messaging recommendations.

        Synthesizes all analysis outputs into creator-actionable guidance.
        """
        recs: list[str] = []

        # Sophistication-based rec.
        if sophistication == "beginner":
            recs.append("Use simple, jargon-free language — your audience is learning the basics.")
        elif sophistication == "advanced":
            recs.append("Lead with frameworks and systems — your audience expects strategic depth.")
        else:
            recs.append("Balance accessible explanations with strategic depth for your mixed-level audience.")

        # Emotional driver rec.
        primary_driver = emotional_drivers[0] if emotional_drivers else "Clarity"
        driver_recs = {
            "Clarity": "Open with clear outcome promises — your audience craves structured understanding.",
            "Confidence": "Use bold, decisive language — your audience wants conviction, not hedging.",
            "Transformation": "Frame every piece as a before/after story — your audience is seeking change.",
            "Belonging": "Reference shared experiences — your audience wants to feel part of a movement.",
            "Curiosity": "Lead with surprising insights or contrarian takes — your audience loves discovery.",
            "Ambition": "Anchor content in measurable outcomes — your audience is goal-driven.",
        }
        recs.append(driver_recs.get(primary_driver, "Lead with clear outcomes over abstract process."))

        # Pain point rec.
        if pain_points:
            primary_pain = pain_points[0]
            recs.append(f'Address "{primary_pain.lower()}" early in your content to earn immediate attention.')

        # CTA rec.
        cta_primary = cta_psychology.get("primary", "tactical")
        cta_recs = {
            "tactical": "End with one specific, actionable step your audience can execute immediately.",
            "authority": "Close by reinforcing your expertise — use credibility-building language in CTAs.",
            "community": "Invite conversation and replies — your audience engages through dialogue.",
        }
        recs.append(cta_recs.get(cta_primary, "End with a clear next action."))

        # Resonance theme rec.
        if resonance_themes:
            primary_theme = resonance_themes[0]
            recs.append(f'Double down on "{primary_theme.lower()}" — this is your audience\'s strongest content signal.')

        return recs[:5]

    def compute_confidence(
        self,
        *,
        script_count: int,
        dna: CreatorProfileOut | None,
        voice: BrandVoiceOut | None,
        joined_text: str,
    ) -> int:
        """Compute audience persona confidence score.

        Formula weights:
          • Script volume (dominant signal)
          • DNA confidence (secondary)
          • Voice maturity (tertiary)
          • Text richness (minor boost)

        Contradictory signals dampen confidence.
        """
        # Base from script count (most important signal).
        base = min(60, 15 + script_count * 5)

        # DNA confidence boost (0-20 points).
        dna_boost = 0
        if dna:
            dna_boost = min(20, int(dna.confidence_score * 0.2))

        # Voice maturity boost (0-10 points).
        voice_boost = 0
        if voice:
            voice_boost = min(10, voice.sample_count * 2)

        # Text richness minor boost (0-5 points).
        text_length = len(joined_text)
        text_boost = min(5, text_length // 2000)

        # Contradictory signal dampening.
        # If both beginner and advanced signals are strong, dampen confidence.
        beginner_score = sum(joined_text.count(kw) for kw in _SOPHISTICATION_SIGNALS["beginner"])
        advanced_score = sum(joined_text.count(kw) for kw in _SOPHISTICATION_SIGNALS["advanced"])
        contradiction_penalty = 0
        if beginner_score > 3 and advanced_score > 3:
            # Both signals present — audience may be mixed.
            ratio = min(beginner_score, advanced_score) / max(beginner_score, advanced_score)
            if ratio > 0.6:
                contradiction_penalty = 10  # Strong contradiction.
            elif ratio > 0.3:
                contradiction_penalty = 5  # Moderate contradiction.

        raw = base + dna_boost + voice_boost + text_boost - contradiction_penalty
        return max(0, min(95, raw))

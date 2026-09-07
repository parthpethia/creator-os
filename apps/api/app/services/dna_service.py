from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING
from uuid import UUID

from fastapi import HTTPException, status

from app.repos.creator_profiles_repo import CreatorProfilesRepository
from app.repos.scripts_repo import ScriptsRepository
from app.schemas.dna import CreatorProfileOut, CreatorProfileUpdateRequest
from app.schemas.scripts import UploadedScriptOut
from app.services.ai_service import AIService

if TYPE_CHECKING:
    from app.services.audience_engine import AudienceEngine

logger = logging.getLogger(__name__)


class DnaService:
    def __init__(
        self,
        scripts_repo: ScriptsRepository,
        creator_profiles_repo: CreatorProfilesRepository,
        ai_service: AIService,
        audience_engine: AudienceEngine | None = None,
    ) -> None:
        self.scripts_repo = scripts_repo
        self.creator_profiles_repo = creator_profiles_repo
        self.ai_service = ai_service
        self.audience_engine = audience_engine

    def _script_texts(self, scripts: list[UploadedScriptOut]) -> list[str]:
        return [s.raw_text.strip() for s in scripts if s.raw_text and s.raw_text.strip()]

    def _joined_text(self, scripts: list[UploadedScriptOut]) -> str:
        return "\n".join(self._script_texts(scripts)).lower()

    def analyze_tone(self, scripts: list[UploadedScriptOut]) -> str:
        text = self._joined_text(scripts)
        score_map = {
            "Educational": sum(text.count(k) for k in ["how to", "framework", "step", "lesson", "teach"]),
            "Bold": sum(text.count(k) for k in ["must", "stop", "never", "truth", "brutal"]),
            "Analytical": sum(text.count(k) for k in ["because", "data", "metric", "system", "strategy"]),
            "Conversational": sum(text.count(k) for k in ["you", "let's", "here's", "imagine", "we"]),
        }
        ranked = [name for name, score in sorted(score_map.items(), key=lambda item: item[1], reverse=True) if score > 0]
        if not ranked:
            return "Educational, Analytical, Conversational"
        return ", ".join(ranked[:4])

    def analyze_hooks(self, scripts: list[UploadedScriptOut]) -> tuple[str, list[str]]:
        text = self._joined_text(scripts)
        patterns: list[str] = []
        if any(token in text for token in ["most creators", "nobody talks about", "you are doing this wrong"]):
            patterns.append("Contrarian opener")
        if any(token in text for token in ["if you", "the reason", "here is why", "because"]):
            patterns.append("Problem-first framing")
        if any(token in text for token in ["in 7 days", "today you will", "result", "outcome"]):
            patterns.append("Outcome promise")
        if any(token in text for token in ["story", "when i", "once i", "last year"]):
            patterns.append("Narrative lead")

        if not patterns:
            patterns = ["Problem-first framing", "Outcome promise"]

        primary = f"{patterns[0]} with {patterns[1].lower()}" if len(patterns) > 1 else patterns[0]
        return primary, patterns[:4]

    def analyze_pacing(self, scripts: list[UploadedScriptOut]) -> str:
        texts = self._script_texts(scripts)
        if not texts:
            return "Balanced and structured pacing"
        avg_words = sum(len(text.split()) for text in texts) / len(texts)
        short_sentences = sum(len(re.findall(r"\b\w+\b", sentence)) <= 12 for text in texts for sentence in re.split(r"[.!?]", text) if sentence.strip())
        long_sentences = sum(len(re.findall(r"\b\w+\b", sentence)) >= 24 for text in texts for sentence in re.split(r"[.!?]", text) if sentence.strip())
        if avg_words < 140 and short_sentences >= long_sentences:
            return "Fast hook, rapid delivery, high momentum"
        if avg_words > 320 or long_sentences > short_sentences:
            return "Deliberate depth with longer explanatory sections"
        return "Fast opening with structured educational depth"

    def analyze_cta(self, scripts: list[UploadedScriptOut]) -> str:
        text = self._joined_text(scripts)
        tactical_terms = sum(text.count(k) for k in ["comment", "save this", "try this", "download", "template"])
        authority_terms = sum(text.count(k) for k in ["follow for", "subscribe", "next lesson", "i will share"])
        if authority_terms > tactical_terms:
            return "Authority-led CTA with ongoing learning loop"
        if tactical_terms > 0:
            return "Tactical action CTA with clear immediate step"
        return "Soft guidance CTA with strategic next action"

    def extract_content_pillars(self, scripts: list[UploadedScriptOut], top_n: int = 5) -> list[str]:
        pillar_dictionary = {
            "Productivity systems": ["productivity", "system", "workflow", "focus", "time"],
            "Creator strategy": ["creator", "content", "brand", "positioning", "niche"],
            "Audience growth": ["audience", "growth", "retention", "reach", "engagement"],
            "Business and monetization": ["business", "offer", "revenue", "monetize", "income"],
            "Execution frameworks": ["framework", "execute", "plan", "implementation", "action"],
            "Mindset and decision making": ["mindset", "decision", "clarity", "discipline", "confidence"],
        }
        text = self._joined_text(scripts)
        scored: list[tuple[str, int]] = []
        for pillar, terms in pillar_dictionary.items():
            score = sum(text.count(term) for term in terms)
            scored.append((pillar, score))
        ranked = [pillar for pillar, score in sorted(scored, key=lambda item: item[1], reverse=True) if score > 0]
        if not ranked:
            return ["Creator strategy", "Execution frameworks", "Audience growth"]
        return ranked[:top_n]

    def derive_strategic_strengths(
        self,
        tone: str,
        hook_patterns: list[str],
        pacing: str,
    ) -> list[str]:
        strengths = []
        if "Contrarian opener" in hook_patterns or "Outcome promise" in hook_patterns:
            strengths.append("Strong hooks that rapidly earn attention")
        if "Educational" in tone or "Analytical" in tone:
            strengths.append("Clear educational framing with strategic clarity")
        if "structured" in pacing.lower() or "depth" in pacing.lower():
            strengths.append("Reliable structure that supports audience trust")
        if not strengths:
            strengths.append("Consistent instructional voice")
        return strengths[:4]

    def derive_opportunity_gaps(
        self,
        tone: str,
        hook_patterns: list[str],
        pacing: str,
    ) -> list[str]:
        gaps: list[str] = []
        if "Conversational" not in tone:
            gaps.append("Increase conversational texture to improve emotional resonance")
        if "Narrative lead" not in hook_patterns:
            gaps.append("Add story-led openings for stronger audience connection")
        if "Fast" in pacing:
            gaps.append("Introduce mid-script pattern interrupts to sustain retention")
        if "Deliberate" in pacing:
            gaps.append("Tighten hook-to-value transition for faster payoff")
        if not gaps:
            gaps.append("Experiment with emotional storytelling contrast")
        return gaps[:4]

    async def analyze(self, user_id: UUID) -> tuple[CreatorProfileOut, int]:
        scripts = await self.scripts_repo.list_by_user(user_id=user_id)
        if not scripts:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Upload scripts before DNA analysis",
            )

        tone = self.analyze_tone(scripts)
        hook_style, hook_patterns = self.analyze_hooks(scripts)
        pacing = self.analyze_pacing(scripts)
        cta_style = self.analyze_cta(scripts)
        content_pillars = self.extract_content_pillars(scripts)
        strengths = self.derive_strategic_strengths(
            tone=tone,
            hook_patterns=hook_patterns,
            pacing=pacing,
        )
        opportunity_gaps = self.derive_opportunity_gaps(
            tone=tone,
            hook_patterns=hook_patterns,
            pacing=pacing,
        )

        confidence_score = min(96, 58 + len(scripts) * 5)
        if len(self._joined_text(scripts)) < 600:
            confidence_score = max(48, confidence_score - 10)

        creator_rules_summary = await self.ai_service.summarize_creator_rules(
            tone=tone,
            hook_style=hook_style,
            pacing=pacing,
            cta_style=cta_style,
            content_pillars=content_pillars,
        )

        profile = CreatorProfileOut(
            user_id=user_id,
            tone=tone,
            hook_style=hook_style,
            hook_style_patterns=hook_patterns,
            pacing=pacing,
            cta_style=cta_style,
            content_pillars=content_pillars,
            strategic_strengths=strengths,
            opportunity_gaps=opportunity_gaps,
            creator_rules_summary=creator_rules_summary,
            confidence_score=confidence_score,
        )
        saved = await self.creator_profiles_repo.upsert(user_id=user_id, profile=profile)

        # Sprint 5: Auto-run audience analysis after DNA.
        # Unified intelligence pipeline — DNA → Voice → Audience.
        if self.audience_engine:
            try:
                await self.audience_engine.analyze(user_id=user_id)
            except Exception:
                # Non-blocking: audience analysis failure should never
                # break the DNA pipeline. It will be available on next run.
                logger.warning(
                    "Audience auto-analysis failed for user %s (non-blocking)",
                    user_id,
                )

        return saved, len(scripts)

    async def get_latest(self, user_id: UUID) -> CreatorProfileOut | None:
        return await self.creator_profiles_repo.get_latest(user_id=user_id)

    async def list_versions(self, user_id: UUID) -> list[dict]:
        return await self.creator_profiles_repo.list_versions(user_id=user_id)

    async def get_version(self, user_id: UUID, version: int) -> CreatorProfileOut | None:
        return await self.creator_profiles_repo.get_version(user_id=user_id, version=version)

    async def update_profile(self, user_id: UUID, req: CreatorProfileUpdateRequest) -> CreatorProfileOut:
        current = await self.get_latest(user_id=user_id)
        if not current:
            current = CreatorProfileOut(
                user_id=user_id,
                tone=req.tone or "Direct, Conversational, Analytical",
                hook_style=req.hook_style or "Questions, Contrarian statements, Curiosity gaps",
                hook_style_patterns=["Direct Address", "Contrarian Premise", "Question Hook"],
                pacing=req.pacing or "Fast opening (0-3s), dense tactical middle, clear singular takeaway.",
                cta_style=req.cta_style or "Value-driven single ask",
                content_pillars=req.content_pillars or ["Core Insights", "Developer Productivity", "Engineering Strategy"],
                strategic_strengths=["Clear articulation", "Authentic technical voice"],
                opportunity_gaps=["Refine hook retention"],
                creator_rules_summary=req.creator_rules_summary or ["Focus on value first", "Keep it concise"],
                brand_rules=req.brand_rules or [],
                avoid_words=req.avoid_words or [],
                preferred_words=req.preferred_words or [],
                confidence_score=75,
                profile_version=1,
            )
            return await self.creator_profiles_repo.save_new_version(user_id=user_id, profile=current)

        if req.tone is not None:
            current.tone = req.tone
        if req.hook_style is not None:
            current.hook_style = req.hook_style
        if req.pacing is not None:
            current.pacing = req.pacing
        if req.cta_style is not None:
            current.cta_style = req.cta_style
        if req.content_pillars is not None:
            current.content_pillars = req.content_pillars
        if req.creator_rules_summary is not None:
            current.creator_rules_summary = req.creator_rules_summary
        if req.brand_rules is not None:
            current.brand_rules = req.brand_rules
        if req.avoid_words is not None:
            current.avoid_words = req.avoid_words
        if req.preferred_words is not None:
            current.preferred_words = req.preferred_words

        return await self.creator_profiles_repo.save_new_version(user_id=user_id, profile=current)


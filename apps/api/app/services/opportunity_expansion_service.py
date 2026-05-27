"""Strategic Opportunity Expansion service.

Sprint 7 — Phase 3: Strategic Opportunity Expansion Engine.

Transforms a matched trend into multiple differentiated strategic angles tailored
to a specific creator's DNA and audience. 
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.repos.creator_profiles_repo import CreatorProfilesRepository
from app.repos.audience_personas_repo import AudiencePersonasRepository
from app.repos.trend_matching_repo import TrendMatchingRepository
from app.repos.trends_repo import TrendsRepository
from app.repos.opportunity_expansion_repo import OpportunityExpansionRepository
from app.schemas.dna import CreatorProfileOut
from app.schemas.audience import AudiencePersonaOut
from app.schemas.opportunity_expansion import (
    EXPANSION_TYPES,
    OpportunityExpansionGenerateResponse,
    OpportunityExpansionOut,
    OpportunityExpansionExplanationOut,
)
from app.services.ai_service import AIService

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Prompts
# ─────────────────────────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """You are the CreatorOS Strategic Opportunity Expansion Engine.

Your job is to take a global trend that has been matched to a creator, and
expand it into highly differentiated strategic angles.

DO NOT generate generic "how to" or trend-chasing ideas. Every angle must be
a distinct strategic positioning that leverages the creator's unique DNA.

You must generate exactly one angle for each requested expansion_type.

Output ONLY valid JSON matching this schema:
{
  "expansions": [
    {
      "expansion_type": "contrarian" | "authority" | "storytelling" | "tactical_breakdown" | "audience_pain_point" | "future_prediction",
      "angle_title": "...",
      "hook_angle": "...",
      "strategic_positioning": "...",
      "differentiation_reason": "...",
      "recommended_cta": "...",
      "content_structure": { "hook": ["..."], "body": ["..."], "cta": ["..."] }
    }
  ]
}
"""


class OpportunityExpansionService:
    """Generates and manages strategic opportunity expansions."""

    def __init__(
        self,
        expansion_repo: OpportunityExpansionRepository,
        trend_matching_repo: TrendMatchingRepository,
        trends_repo: TrendsRepository,
        creator_profiles_repo: CreatorProfilesRepository,
        audience_personas_repo: AudiencePersonasRepository,
        ai_service: AIService,
    ) -> None:
        self.expansion_repo = expansion_repo
        self.matching_repo = trend_matching_repo
        self.trends_repo = trends_repo
        self.profiles_repo = creator_profiles_repo
        self.audience_repo = audience_personas_repo
        self.ai_service = ai_service

    # ─────────────────────────────────────────────────────────────────────
    # Public API
    # ─────────────────────────────────────────────────────────────────────

    async def generate_expansions(
        self,
        trend_match_id: str,
        user_id: UUID,
    ) -> OpportunityExpansionGenerateResponse:
        """Generate differentiated strategic angles for a matched trend."""
        errors: list[str] = []
        warnings: list[str] = []

        # 1. Load context
        match_data = await self.matching_repo.get_match_by_id(trend_match_id, user_id)
        if not match_data:
            return OpportunityExpansionGenerateResponse(
                status="failed",
                trend_match_id=trend_match_id,
                errors=["Trend match not found or access denied."],
            )

        trend_signal_id = match_data.get("trend_signal_id")
        trend_data = await self._get_trend_metadata(trend_signal_id)
        if not trend_data:
            return OpportunityExpansionGenerateResponse(
                status="failed",
                trend_match_id=trend_match_id,
                errors=["Underlying trend signal no longer exists."],
            )

        profile = await self.profiles_repo.get_by_user(user_id)
        audience = await self.audience_repo.get_default(user_id)

        # 2. Check creator DNA strength
        if not profile or (profile.confidence_score or 0) < 50:
            logger.warning("expansion_weak_dna user=%s match=%s", user_id, trend_match_id)
            warnings.append("Creator DNA is weak or missing. Angles may lack deep differentiation.")
            status = "weak_dna"
        else:
            status = "completed"

        # 3. Request generation from AI
        try:
            prompt = self._build_generation_prompt(match_data, trend_data, profile, audience)
            ai_response = await self.ai_service.generate_json(
                system_prompt=_SYSTEM_PROMPT,
                user_prompt=prompt,
                temperature=0.8, # slightly higher for creative angles
            )
        except Exception as exc:
            logger.error("expansion_ai_failed match=%s error=%s", trend_match_id, exc)
            return OpportunityExpansionGenerateResponse(
                status="failed",
                trend_match_id=trend_match_id,
                errors=[f"AI generation failed: {exc}"],
            )

        # 4. Process and score expansions
        raw_expansions = ai_response.get("expansions", [])
        if not isinstance(raw_expansions, list):
            return OpportunityExpansionGenerateResponse(
                status="failed",
                trend_match_id=trend_match_id,
                errors=["AI returned malformed expansions format."],
            )

        to_persist: list[dict[str, Any]] = []
        generic_filtered = 0
        low_novelty = 0

        # Base saturation risk from the original trend
        base_saturation = match_data.get("saturation_score", 0.0)

        for raw_exp in raw_expansions:
            exp_type = raw_exp.get("expansion_type")
            if exp_type not in EXPANSION_TYPES:
                continue

            # Calculate scores
            novelty = self.calculate_novelty_score(raw_exp, profile, trend_data)
            alignment = self.calculate_alignment_score(raw_exp, match_data)
            
            # Penalize saturation if the angle is generic
            sat_risk = base_saturation
            if novelty < 40:
                sat_risk = min(sat_risk + 20, 100.0)

            # Filter generic spam
            if novelty < 20 or self.detect_generic_angles(raw_exp):
                generic_filtered += 1
                continue
                
            if novelty < 50:
                low_novelty += 1

            to_persist.append({
                "trend_match_id": trend_match_id,
                "user_id": str(user_id),
                "expansion_type": exp_type,
                "angle_title": raw_exp.get("angle_title", "")[:200],
                "hook_angle": raw_exp.get("hook_angle", ""),
                "strategic_positioning": raw_exp.get("strategic_positioning", ""),
                "differentiation_reason": raw_exp.get("differentiation_reason", ""),
                "recommended_cta": raw_exp.get("recommended_cta", ""),
                "content_structure": raw_exp.get("content_structure", {}),
                "novelty_score": round(novelty, 2),
                "saturation_risk": round(sat_risk, 2),
                "alignment_score": round(alignment, 2),
            })

        # 5. Persist
        persisted = 0
        if to_persist:
            try:
                # Clear old expansions for this match before inserting new ones
                await self.expansion_repo.delete_expansions_for_match(trend_match_id, user_id)
                persisted = await self.expansion_repo.upsert_expansions(user_id, to_persist)
            except Exception as exc:
                logger.error("expansion_persist_failed match=%s error=%s", trend_match_id, exc)
                errors.append("Failed to save generated expansions.")
                status = "failed"

        # 6. Determine confidence summary
        confidence = "low"
        if status != "failed" and persisted > 0:
            if status == "weak_dna":
                confidence = "low"
                confidence_summary = "Low confidence due to weak Creator DNA."
            elif low_novelty > len(to_persist) / 2:
                confidence = "medium"
                confidence_summary = "Generated angles, but many have low differentiation."
            else:
                confidence = "high"
                confidence_summary = "Generated highly differentiated strategic angles."
        else:
            confidence_summary = "Failed to generate usable angles."

        if not persisted and not errors:
            status = "failed"
            errors.append("All generated angles were filtered as generic.")

        logger.info(
            "expansion_generated match=%s user=%s status=%s persisted=%d filtered=%d",
            trend_match_id, user_id, status, persisted, generic_filtered
        )

        return OpportunityExpansionGenerateResponse(
            status=status,
            expansions_generated=persisted,
            generic_angles_filtered=generic_filtered,
            low_novelty_detected=low_novelty,
            trend_match_id=trend_match_id,
            confidence_level=confidence,
            confidence_summary=confidence_summary,
            warnings=warnings,
            errors=errors,
        )

    async def get_expansions(
        self,
        trend_match_id: str,
        user_id: UUID,
    ) -> list[OpportunityExpansionOut]:
        """Get all generated expansions for a match."""
        rows = await self.expansion_repo.get_expansions_for_match(trend_match_id, user_id)
        return [OpportunityExpansionOut(**row) for row in rows]

    async def get_explanation(
        self,
        expansion_id: str,
        user_id: UUID,
    ) -> OpportunityExpansionExplanationOut | None:
        """Get detailed explanation for a specific angle."""
        row = await self.expansion_repo.get_expansion_by_id(expansion_id, user_id)
        if not row:
            return None

        # Load context
        match_data = await self.matching_repo.get_match_by_id(row["trend_match_id"], user_id)
        profile = await self.profiles_repo.get_by_user(user_id)
        audience = await self.audience_repo.get_default(user_id)

        warnings = []
        if not profile or (profile.confidence_score or 0) < 60:
            warnings.append("Creator DNA confidence is low. Angle may not be fully personalized.")
        if not audience:
            warnings.append("No audience persona. Angle might miss specific pain points.")
        if row["novelty_score"] < 40:
            warnings.append("Novelty score is low. This angle might blend in with typical creator takes.")

        confidence = "high"
        if warnings:
            confidence = "medium" if len(warnings) == 1 else "low"

        # Deterministic generation of explanation text based on scores and type
        why_this = self._generate_why_this_angle(row["expansion_type"], row["novelty_score"])
        dna_detail = self._generate_dna_detail(row, profile)
        aud_detail = self._generate_audience_detail(row, audience)

        return OpportunityExpansionExplanationOut(
            expansion_id=row["id"],
            trend_match_id=row["trend_match_id"],
            expansion_type=row["expansion_type"],
            angle_title=row["angle_title"],
            why_this_angle=why_this,
            differentiation_reason=row["differentiation_reason"],
            strategic_positioning=row["strategic_positioning"],
            novelty_score=row["novelty_score"],
            saturation_risk=row["saturation_risk"],
            alignment_score=row["alignment_score"],
            dna_alignment_detail=dna_detail,
            audience_fit_detail=aud_detail,
            confidence_level=confidence,
            warnings=warnings,
        )

    # ─────────────────────────────────────────────────────────────────────
    # Strategic Logic
    # ─────────────────────────────────────────────────────────────────────

    def calculate_novelty_score(
        self,
        expansion: dict[str, Any],
        profile: CreatorProfileOut | None,
        trend: dict[str, Any],
    ) -> float:
        """Calculate how novel this angle is vs generic takes.
        
        This uses heuristics to penalize generic words and reward unique combinations.
        """
        positioning = str(expansion.get("strategic_positioning", "")).lower()
        title = str(expansion.get("angle_title", "")).lower()
        
        score = 70.0 # start at baseline

        generic_phrases = ["how to", "top 5", "secret to", "ultimate guide", "why you should"]
        for p in generic_phrases:
            if p in title or p in positioning:
                score -= 15

        # Reward profile alignment if profile exists
        if profile and profile.strategic_strengths:
            for strength in profile.strategic_strengths:
                if strength.lower() in positioning:
                    score += 15
                    break

        # Cap
        return min(max(score, 0.0), 100.0)

    def calculate_alignment_score(
        self,
        expansion: dict[str, Any],
        match_data: dict[str, Any],
    ) -> float:
        """Calculate how well this angle aligns with the original match's reasoning."""
        # Baseline alignment comes from the match's own opportunity score
        base = match_data.get("opportunity_score", 50.0)
        
        # We can add small variations based on expansion type
        exp_type = expansion.get("expansion_type")
        modifiers = {
            "authority": +5,
            "audience_pain_point": +10, # Always strong alignment
            "contrarian": -5,           # Inherently slightly less aligned to norm
        }
        
        score = base + modifiers.get(exp_type, 0)
        return min(max(score, 0.0), 100.0)

    def detect_generic_angles(self, expansion: dict[str, Any]) -> bool:
        """Filter out obvious spam/low-effort angles."""
        title = expansion.get("angle_title", "")
        if len(title) < 10:
            return True
        
        positioning = expansion.get("strategic_positioning", "")
        if "general overview" in positioning.lower() or "basic summary" in positioning.lower():
            return True
            
        return False

    # ─────────────────────────────────────────────────────────────────────
    # Private Helpers
    # ─────────────────────────────────────────────────────────────────────

    async def _get_trend_metadata(self, trend_signal_id: str | None) -> dict[str, Any]:
        if not trend_signal_id:
            return {}
        try:
            response = (
                self.trends_repo.db.client.table("trend_signals")
                .select("topic, description, source")
                .eq("id", trend_signal_id)
                .limit(1)
                .execute()
            )
            return response.data[0] if response.data else {}
        except Exception:
            return {}

    def _build_generation_prompt(
        self,
        match: dict[str, Any],
        trend: dict[str, Any],
        profile: CreatorProfileOut | None,
        audience: AudiencePersonaOut | None,
    ) -> str:
        prompt = f"TREND TOPIC: {trend.get('topic')}\n"
        prompt += f"TREND SOURCE: {trend.get('source')}\n"
        prompt += f"TREND DESCRIPTION: {trend.get('description')}\n\n"
        
        prompt += f"MATCH REASONING: {match.get('strategic_reason')}\n\n"

        if profile:
            prompt += "CREATOR DNA:\n"
            prompt += f"- Tone: {profile.tone}\n"
            prompt += f"- Hook Style: {profile.hook_style}\n"
            prompt += f"- Pillars: {', '.join(profile.content_pillars)}\n"
            prompt += f"- Strengths: {', '.join(profile.strategic_strengths)}\n\n"

        if audience:
            prompt += "AUDIENCE PERSONA:\n"
            prompt += f"- Pain Points: {', '.join(audience.pain_points)}\n"
            prompt += f"- Aspirations: {', '.join(audience.aspiration_themes)}\n\n"

        prompt += "INSTRUCTIONS:\n"
        prompt += "Generate EXACTLY ONE angle for each of the following types:\n"
        prompt += ", ".join(EXPANSION_TYPES) + "\n\n"
        prompt += "Make sure 'differentiation_reason' clearly explains WHY this angle won't be made by a thousand other creators."
        return prompt

    def _generate_why_this_angle(self, exp_type: str, novelty: float) -> str:
        types = {
            "contrarian": "Challenges the consensus view of this trend.",
            "authority": "Positions you as an expert synthesizing the trend.",
            "storytelling": "Humanizes the trend through narrative.",
            "tactical_breakdown": "Provides actionable steps rather than just commentary.",
            "audience_pain_point": "Connects the trend directly to a specific audience struggle.",
            "future_prediction": "Looks past the current trend to what happens next."
        }
        base = types.get(exp_type, "Offers a unique perspective on the trend.")
        if novelty > 80:
            return base + " Highly differentiated from generic takes."
        elif novelty < 40:
            return base + " Note: This is a relatively common angle and requires strong execution."
        return base

    def _generate_dna_detail(self, row: dict[str, Any], profile: CreatorProfileOut | None) -> str:
        if not profile:
            return "No Creator DNA available to verify alignment."
        return f"Aligns with your tone ({profile.tone}) and utilizes your established hook style."

    def _generate_audience_detail(self, row: dict[str, Any], audience: AudiencePersonaOut | None) -> str:
        if not audience:
            return "No audience persona available to verify fit."
        return f"Addresses key audience drivers identified in your persona."

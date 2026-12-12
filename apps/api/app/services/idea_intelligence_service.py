"""Idea Intelligence Pipeline — Grounded LLM + Evidence-Driven Idea Generation.

Integrates:
- Creator DNA (global identity, voice, format-specific DNA, preferences)
- Audience hypotheses (AudiencePersonasRepository)
- Recent content (uploaded_scripts + social_content)
- Performance patterns & evidence (positive & negative, baseline-compared)
- Saved ideas & creator feedback (soft preference adaptation without permanent topic bans)
"""

from __future__ import annotations

import logging
import re
from typing import Any
from uuid import UUID

from app.repos.audience_personas_repo import AudiencePersonasRepository
from app.repos.creator_profiles_repo import CreatorProfilesRepository
from app.repos.evidence_repo import EvidenceRepository
from app.repos.idea_feedback_repo import IdeaFeedbackRepository
from app.repos.ideas_repo import IdeasRepository
from app.repos.pattern_repo import PatternRepository
from app.repos.scripts_repo import ScriptsRepository
from app.repos.social_content_repo import SocialContentRepository
from app.repos.supabase_client import RepositoryError
from app.schemas.dna import CreatorProfileOut
from app.schemas.ideas import IdeaOut, IdeaScoreBreakdown
from app.services.ai_service import AIService

logger = logging.getLogger(__name__)


def _extract_keywords(text: str) -> set[str]:
    stop = {"the", "and", "for", "with", "that", "this", "your", "from", "into", "what", "how", "why"}
    return {
        tok
        for tok in re.findall(r"[a-zA-Z0-9]+", (text or "").lower())
        if len(tok) >= 4 and tok not in stop
    }


class IdeaIntelligenceService:
    """Live Idea Intelligence pipeline incorporating DNA, evidence, patterns, audience, and feedback."""

    def __init__(
        self,
        profiles_repo: CreatorProfilesRepository | None = None,
        pattern_repo: PatternRepository | None = None,
        evidence_repo: EvidenceRepository | None = None,
        feedback_repo: IdeaFeedbackRepository | None = None,
        content_repo: SocialContentRepository | None = None,
        ai_service: AIService | None = None,
        scripts_repo: ScriptsRepository | None = None,
        audience_repo: AudiencePersonasRepository | None = None,
        ideas_repo: IdeasRepository | None = None,
    ) -> None:
        self.profiles_repo = profiles_repo or CreatorProfilesRepository()
        self.pattern_repo = pattern_repo or PatternRepository()
        self.evidence_repo = evidence_repo or EvidenceRepository()
        self.feedback_repo = feedback_repo or IdeaFeedbackRepository()
        self.content_repo = content_repo or SocialContentRepository()
        self.ai_service = ai_service or AIService()
        self.scripts_repo = scripts_repo or ScriptsRepository()
        self.audience_repo = audience_repo or AudiencePersonasRepository()
        self.ideas_repo = ideas_repo or IdeasRepository()

    async def build_context(
        self,
        user_id: UUID,
        profile: CreatorProfileOut,
        goal: str | None = None,
        platform: str | None = None,
        niche: str | None = None,
        content_style: str | None = None,
    ) -> dict[str, Any]:
        """Assemble structured, bounded context for idea generation."""
        patterns = await self.pattern_repo.list_by_user(user_id)
        winning_patterns = [p for p in patterns if p.get("direction") == "POSITIVE"]
        negative_patterns = [p for p in patterns if p.get("direction") == "NEGATIVE"]

        # Recent social content + uploaded scripts to understand active themes & avoid verbatim repeats
        recent_content = await self.content_repo.list_by_user(user_id, limit=15)
        recent_titles = [c.get("title") for c in recent_content if c.get("title")]

        try:
            recent_scripts = await self.scripts_repo.list_by_user(user_id=user_id, limit=10)
            for s in recent_scripts:
                label = getattr(s, "title", None) or getattr(s, "file_name", None)
                if label and label not in recent_titles:
                    recent_titles.append(label)
        except RepositoryError:
            raise
        except Exception as exc:
            logger.debug("Non-critical scripts context lookup skipped: %s", exc)

        # Saved and historical ideas to map feedback IDs to real angles
        saved_ideas: list[dict[str, Any]] = []
        idea_lookup: dict[str, IdeaOut] = {}
        try:
            existing_ideas = await self.ideas_repo.list_by_user(user_id=user_id, limit=40)
            for item in existing_ideas:
                idea_lookup[str(item.id)] = item
                if item.is_saved:
                    saved_ideas.append(
                        {
                            "title": item.topic_title,
                            "format": item.recommended_format,
                            "goal": item.strategic_goal,
                        }
                    )
        except RepositoryError:
            raise
        except Exception as exc:
            logger.debug("Non-critical saved ideas lookup skipped: %s", exc)

        # Feedback signals (positive & negative)
        feedback = await self.feedback_repo.get_recent_feedback_signals(user_id, limit=30)
        positive_angles: list[dict[str, Any]] = []
        negative_angles: list[dict[str, Any]] = []
        for row in feedback.get("positive", []):
            ref = idea_lookup.get(str(row.get("idea_id", "")))
            positive_angles.append(
                {
                    "idea_id": row.get("idea_id"),
                    "action": row.get("action"),
                    "title": ref.topic_title if ref else None,
                    "notes": row.get("notes"),
                }
            )
        for row in feedback.get("negative", []):
            ref = idea_lookup.get(str(row.get("idea_id", "")))
            negative_angles.append(
                {
                    "idea_id": row.get("idea_id"),
                    "action": row.get("action"),
                    "title": ref.topic_title if ref else None,
                    "notes": row.get("notes"),
                }
            )

        # Audience hypothesis (separate from creator identity)
        audience_hypothesis: dict[str, Any] = {}
        try:
            persona = await self.audience_repo.get_default(user_id=user_id)
            if persona:
                audience_hypothesis = {
                    "target_audience": persona.name,
                    "sophistication_level": persona.sophistication_level,
                    "pain_points": persona.pain_points[:5],
                    "aspiration_themes": persona.aspiration_themes[:5],
                    "resonance_themes": persona.resonance_themes[:5],
                    "is_hypothesis": persona.is_hypothesis,
                }
        except RepositoryError:
            raise
        except Exception as exc:
            logger.debug("Non-critical audience lookup skipped: %s", exc)

        dna_json = getattr(profile, "dna_json", None) or {}
        format_dna = dna_json.get("format_dna", {}) if isinstance(dna_json, dict) else {}
        preferences = dna_json.get("preferences", {}) if isinstance(dna_json, dict) else {}

        pillars = profile.content_pillars if profile.content_pillars else ([niche] if niche else ["Creator Strategy"])
        avoid_words = getattr(profile, "avoid_words", []) or []
        chosen_platform = platform or (
            "YouTube" if (content_style or "").lower() == "long-form" else "Instagram"
        )
        effective_style = content_style or getattr(profile, "preferred_content_style", None) or "mixed"

        return {
            "creator_profile": {
                "niche": niche or (pillars[0] if pillars else "General"),
                "tone": profile.tone,
                "hook_style": profile.hook_style,
                "pacing": profile.pacing,
                "cta_style": profile.cta_style,
                "content_pillars": pillars,
                "opportunity_gaps": profile.opportunity_gaps,
                "strategic_strengths": profile.strategic_strengths,
                "avoid_words": avoid_words,
                "preferred_words": getattr(profile, "preferred_words", []),
                "brand_rules": getattr(profile, "brand_rules", []),
                "topics_to_explore": preferences.get("topics_to_explore", []),
                "topics_to_avoid": preferences.get("topics_to_avoid", []),
            },
            "format_dna": format_dna,
            "audience_hypothesis": audience_hypothesis,
            "winning_patterns": winning_patterns,
            "negative_patterns": negative_patterns,
            "recent_titles": recent_titles[:10],
            "saved_ideas": saved_ideas[:6],
            "positive_feedback": positive_angles[:8],
            "negative_feedback": negative_angles[:8],
            "positive_feedback_ideas": [f.get("idea_id") for f in feedback.get("positive", [])],
            "negative_feedback_ideas": [f.get("idea_id") for f in feedback.get("negative", [])],
            "preferred_goal": goal or "Growth",
            "preferred_platform": chosen_platform,
            "content_style": effective_style,
        }

    def generate_opportunities(self, context: dict[str, Any]) -> list[dict[str, Any]]:
        """Identify strategic content opportunities from winning and gap signals."""
        opportunities = []
        winning = context.get("winning_patterns", [])
        negative = context.get("negative_patterns", [])
        pillars = context["creator_profile"]["content_pillars"]
        recent = " ".join(context.get("recent_titles", [])).lower()

        # 1. Winning pattern expansion
        for p in winning[:4]:
            p_key = p.get("pattern_key", "")
            if p_key.startswith("topic:"):
                topic = p_key.split(":", 1)[1].replace("_", " ")
                opportunities.append({
                    "type": "WINNING_TOPIC_EXPANSION",
                    "topic": topic,
                    "reason": f"Topic has proven strong performance ({p.get('statement')})",
                    "pattern": p,
                })
            elif p_key.startswith("hook:"):
                hook_type = p_key.split(":", 1)[1].replace("_", " ")
                opportunities.append({
                    "type": "WINNING_HOOK_VARIATION",
                    "hook_type": hook_type,
                    "reason": f"Hook pattern consistently outperforms baseline ({p.get('statement')})",
                    "pattern": p,
                })
            elif p_key.startswith("format:"):
                fmt = p_key.split(":", 1)[1].replace("_", " ")
                opportunities.append({
                    "type": "WINNING_FORMAT_EXPANSION",
                    "format": fmt,
                    "reason": f"Format shows above-baseline reach/saves ({p.get('statement')})",
                    "pattern": p,
                })

        # 2. Content gap exploration (pillars not covered recently)
        for pillar in pillars:
            if pillar.lower() not in recent:
                opportunities.append({
                    "type": "CONTENT_GAP",
                    "topic": pillar,
                    "reason": f"Core pillar '{pillar}' has not been covered in recent content",
                })

        # 3. Weak pattern avoidance guardrails
        for np in negative:
            p_key = np.get("pattern_key", "")
            opportunities.append({
                "type": "WEAK_PATTERN_AVOIDANCE",
                "avoid": p_key,
                "reason": f"Underperformed baseline: {np.get('statement')}",
            })

        return opportunities

    def _preferred_formats_for_style(self, content_style: str | None, platform: str | None = None) -> list[str]:
        style = (content_style or "").strip().lower()
        plat = (platform or "").strip().lower()
        if style in {"long-form", "long_form", "long", "youtube"}:
            return ["long-form", "YouTube Video", "Thread", "long-form"]
        if style in {"short-form", "short_form", "short", "reels"}:
            return ["Reel", "short-form", "Carousel", "Reel"]
        if plat == "instagram":
            return ["Reel", "Carousel", "Reel", "Carousel"]
        return ["Reel", "Carousel", "long-form", "Thread"]

    def _feedback_score_adjustment(
        self,
        title: str,
        hook: str,
        recommended_format: str,
        context: dict[str, Any],
    ) -> float:
        """Apply soft preference signals without permanently banning an entire topic."""
        candidate_kw = _extract_keywords(f"{title} {hook}")
        delta = 0.0

        for pos in context.get("positive_feedback", []):
            ref_kw = _extract_keywords(f"{pos.get('title') or ''} {pos.get('notes') or ''}")
            overlap = len(candidate_kw & ref_kw)
            if overlap:
                delta += min(8.0, overlap * 3.0)

        for saved in context.get("saved_ideas", []):
            ref_kw = _extract_keywords(saved.get("title") or "")
            overlap = len(candidate_kw & ref_kw)
            if overlap and recommended_format.lower() == str(saved.get("format") or "").lower():
                delta += 3.0

        for neg in context.get("negative_feedback", []):
            action = str(neg.get("action") or "").upper()
            ref_kw = _extract_keywords(f"{neg.get('title') or ''} {neg.get('notes') or ''}")
            overlap = len(candidate_kw & ref_kw)
            if overlap >= 2 or (neg.get("notes") and str(neg["notes"]).lower() in f"{title} {hook}".lower()):
                # Stronger down-rank on exact style/angle match, never a hard permanent topic ban
                delta -= 10.0 if action == "NOT_MY_STYLE" else 6.0
            elif overlap == 1:
                delta -= 2.5

        return delta

    def _synthesize_ideas_deterministically(
        self,
        user_id: UUID,
        context: dict[str, Any],
        opportunities: list[dict[str, Any]],
        count: int = 12,
    ) -> list[IdeaOut]:
        """Deterministic evidence-driven fallback grounded in creator DNA, style, audience & feedback."""
        creator = context["creator_profile"]
        niche = creator["niche"]
        platform = context["preferred_platform"]
        goal = context["preferred_goal"]
        content_style = context.get("content_style")
        winning = context.get("winning_patterns", [])
        negative = context.get("negative_patterns", [])
        audience = context.get("audience_hypothesis") or {}
        audience_label = audience.get("target_audience") or "Target creators in your niche"
        explicit_avoid = [w.lower() for w in (creator.get("topics_to_avoid") or []) + (creator.get("avoid_words") or [])]
        negative_topic_tokens = [
            np.get("pattern_key", "").split(":", 1)[1].replace("_", " ").lower()
            for np in negative
            if np.get("pattern_key", "").startswith("topic:")
        ]
        all_suppressed = explicit_avoid + negative_topic_tokens

        winning_topics = [
            p.get("pattern_key", "").split(":", 1)[1].replace("_", " ")
            for p in winning if p.get("pattern_key", "").startswith("topic:")
        ]
        winning_hooks = [
            p.get("pattern_key", "").split(":", 1)[1].replace("_", " ")
            for p in winning if p.get("pattern_key", "").startswith("hook:")
        ]

        active_hook = winning_hooks[0] if winning_hooks else "question"
        pillars = creator.get("content_pillars") or [niche]
        candidate_topics = [
            t for t in (winning_topics + pillars + (creator.get("topics_to_explore") or []))
            if t and not any(av in t.lower() or t.lower() in av for av in all_suppressed)
        ]
        # Preserve order cleanly without duplicates
        seen_t: set[str] = set()
        unique_topics: list[str] = []
        for t in candidate_topics:
            key = t.strip().lower()
            if key not in seen_t:
                seen_t.add(key)
                unique_topics.append(t.strip())
        if not unique_topics:
            unique_topics = [winning_topics[0] if winning_topics else niche]

        top_topic = unique_topics[0]
        second_topic = unique_topics[1] if len(unique_topics) > 1 else top_topic
        gap_topic = (creator.get("opportunity_gaps") or [f"fresh perspective on {top_topic}"])[0]
        if any(av in gap_topic.lower() for av in all_suppressed):
            gap_topic = f"fresh perspective on {top_topic}"
        preferred_formats = self._preferred_formats_for_style(content_style, platform=platform)

        templates: list[tuple[str, str, str, str, str, str, bool]] = [
            (
                f"3 {top_topic} mistakes stalling your progress",
                f"What if your {top_topic} workflow is missing the simplest lever?",
                "question",
                preferred_formats[0],
                "Authority",
                "Growth",
                False,
            ),
            (
                f"Top 5 {top_topic} checklist steps to save for your next routine",
                f"Save this step-by-step {top_topic} routine for consistent results.",
                "list",
                preferred_formats[3],
                "Evergreen",
                "Authority",
                False,
            ),
            (
                f"The contrarian breakdown of {top_topic} that actually scales",
                f"Stop repeating outdated advice about {top_topic} - test this structure instead.",
                "contrarian",
                preferred_formats[1],
                "Viral",
                "Growth",
                False,
            ),
            (
                f"How I rebuilt my {top_topic} system from scratch",
                f"The exact shift that turned {top_topic} from guesswork into repeatability.",
                "story",
                preferred_formats[2],
                "Community",
                "Engagement",
                False,
            ),
            (
                f"The hidden bottleneck inside most {second_topic} workflows",
                f"Fix this single step in {second_topic} before scaling output.",
                "problem",
                preferred_formats[0],
                "Authority",
                "Retention",
                False,
            ),
            (
                f"5-minute {second_topic} diagnostic for serious practitioners",
                f"Run these 3 checks on your {second_topic} process this week.",
                "how_to",
                preferred_formats[1],
                "Educational",
                "Authority",
                False,
            ),
            (
                f"[Experimental] Testing {gap_topic[:60]} for your audience",
                f"Here is an unexpected angle on {top_topic} we haven't pushed yet.",
                "contrarian",
                preferred_formats[0],
                "Experimental",
                goal,
                True,
            ),
        ]

        # Prioritize templates matching winning hook style and winning formats (keeping experimental lower unless needed)
        winning_formats = [
            p.get("pattern_key", "").split(":", 1)[1].lower()
            for p in winning if p.get("pattern_key", "").startswith("format:")
        ]
        favored_hook = active_hook.lower()
        templates.sort(
            key=lambda item: (
                1 if item[6] else 0,
                0 if (item[2].lower() == favored_hook or (winning_formats and item[3].lower() in winning_formats)) else 1,
            )
        )

        # Negative pattern penalty tracking
        weak_tokens = {np.get("pattern_key", "").split(":")[-1].lower() for np in negative if np.get("pattern_key")}

        ideas: list[IdeaOut] = []
        for title, hook, hook_style, fmt, category, strat_goal, is_exp in templates:
            matched_pattern = None
            for p in winning:
                p_key_lower = p.get("pattern_key", "").lower()
                if hook_style in p_key_lower or any(ct.lower() in p_key_lower for ct in unique_topics):
                    matched_pattern = p
                    break

            evidence_items = []
            if matched_pattern:
                evidence_items.append({
                    "pattern_key": matched_pattern.get("pattern_key"),
                    "statement": matched_pattern.get("statement"),
                    "strength": matched_pattern.get("strength"),
                    "confidence": matched_pattern.get("confidence"),
                    "observation_count": matched_pattern.get("observation_count", 0),
                })
                why_creator = f"Backed by verified {platform} evidence: {matched_pattern.get('statement')}"
                ev_strength = float(matched_pattern.get("strength", 1.3))
            elif is_exp:
                why_creator = f"Experimental angle targeting underexplored opportunity: {gap_topic}."
                ev_strength = 0.85
            else:
                why_creator = f"Grounded in your core pillar '{top_topic}' and {creator['tone']} voice."
                ev_strength = 1.0

            fb_delta = self._feedback_score_adjustment(title, hook, fmt, context)
            weak_penalty = 6.0 if any(wt in f"{title} {hook}".lower() for wt in weak_tokens if wt) else 0.0
            creator_fit = int(max(55, min(98, 86 + (6 if matched_pattern else 0) + fb_delta - weak_penalty)))
            strat_score = int(max(55, min(98, 87 + (4 if strat_goal.lower() == (goal or "").lower() else 0) + fb_delta - weak_penalty)))

            ideas.append(
                IdeaOut(
                    user_id=user_id,
                    topic_title=title,
                    hook_angle=hook,
                    why_fits_dna=why_creator,
                    creator_alignment_rationale=f"Tailored for {platform} {fmt} delivery matching your {creator['tone']} voice ({hook_style} opener).",
                    recommended_format=fmt,
                    category=category,
                    strategic_goal=strat_goal,
                    strategic_value_score=strat_score,
                    scores=IdeaScoreBreakdown(
                        creator_fit=creator_fit,
                        audience_fit=84,
                        trend_momentum=82,
                        originality=90 if is_exp else 84,
                        execution_difficulty=40 if "long" not in fmt.lower() else 60,
                        overall_opportunity=strat_score,
                    ),
                    why_this_creator=why_creator,
                    why_now=f"Adapted for your {content_style or 'balanced'} content style on {platform}.",
                    supporting_evidence=evidence_items,
                    novelty_score=90 if is_exp else 84,
                    creator_fit_score=creator_fit,
                    evidence_strength=ev_strength,
                    outcome_status="GENERATED",
                    generation_source="fallback",
                    is_experimental=is_exp,
                    target_audience=audience_label,
                )
            )

        return ideas[:count]

    async def generate_ideas(
        self,
        user_id: UUID,
        profile: CreatorProfileOut,
        count: int = 12,
        goal: str | None = None,
        platform: str | None = None,
        niche: str | None = None,
        content_style: str | None = None,
    ) -> list[IdeaOut]:
        """Execute grounded LLM idea generation with deterministic evidence fallback."""
        context = await self.build_context(
            user_id=user_id,
            profile=profile,
            goal=goal,
            platform=platform,
            niche=niche,
            content_style=content_style,
        )
        opportunities = self.generate_opportunities(context)
        context["opportunities"] = opportunities[:6]

        ideas: list[IdeaOut] = []
        llm_items = None
        if self.ai_service and hasattr(self.ai_service, "generate_grounded_ideas"):
            llm_items = await self.ai_service.generate_grounded_ideas(
                user_id=user_id,
                context=context,
                count=count,
            )

        if llm_items:
            for item in llm_items[:count]:
                fb_delta = self._feedback_score_adjustment(
                    item.topic_title,
                    item.hook_angle,
                    item.suggested_format,
                    context,
                )
                base_score = int(max(60, min(98, (82 if item.is_experimental else 89) + fb_delta)))
                ideas.append(
                    IdeaOut(
                        user_id=user_id,
                        topic_title=item.topic_title,
                        hook_angle=item.hook_angle,
                        why_fits_dna=item.why_fits_creator,
                        creator_alignment_rationale=item.evidence_or_rationale,
                        recommended_format=item.suggested_format,
                        category=item.category,
                        strategic_goal=item.strategic_goal or context["preferred_goal"],
                        strategic_value_score=base_score,
                        scores=IdeaScoreBreakdown(
                            creator_fit=base_score,
                            audience_fit=86,
                            trend_momentum=84,
                            originality=91 if item.is_experimental else 85,
                            execution_difficulty=45,
                            overall_opportunity=base_score,
                        ),
                        why_this_creator=item.why_fits_creator,
                        why_now=item.evidence_or_rationale,
                        supporting_evidence=[{"rationale": item.evidence_or_rationale, "source": "llm_grounded"}],
                        novelty_score=91 if item.is_experimental else 84,
                        creator_fit_score=base_score,
                        evidence_strength=0.9 if item.is_experimental else 1.25,
                        outcome_status="GENERATED",
                        generation_source="live",
                        is_experimental=item.is_experimental,
                        target_audience=item.target_audience,
                    )
                )
        else:
            ideas = self._synthesize_ideas_deterministically(
                user_id=user_id,
                context=context,
                opportunities=opportunities,
                count=count,
            )

        # Transparent ranking respecting creator fit, evidence, goal, format style & feedback
        norm_goal = (goal or "").strip().lower()
        preferred_style = (context.get("content_style") or "").lower()

        def rank_score(idea: IdeaOut) -> float:
            score = float(idea.creator_fit_score) + (idea.evidence_strength * 10.0)
            if norm_goal and idea.strategic_goal.lower() == norm_goal:
                score += 5.0
            if preferred_style and preferred_style in {"short-form", "short_form"} and "short" in idea.recommended_format.lower():
                score += 6.0
            if preferred_style and preferred_style in {"long-form", "long_form"} and "long" in idea.recommended_format.lower():
                score += 6.0
            return score

        ideas.sort(key=rank_score, reverse=True)
        return ideas[:count]

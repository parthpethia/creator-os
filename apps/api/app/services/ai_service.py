import hashlib
import random
from uuid import UUID

from app.schemas.dna import CreatorProfileOut
from app.schemas.ideas import IdeaOut
from app.schemas.scripts import GeneratedScriptOut, UploadedScriptOut


class AIService:
    """Mock AI service that produces input-aware outputs.

    Unlike a hardcoded mock, this uses actual script content and profile
    data to produce differentiated outputs per user. Swap with a real
    LLM provider (OpenAI, Anthropic) when ready.
    """

    def _seed_from(self, *parts: str) -> random.Random:
        """Create a deterministic RNG seeded from input data."""
        combined = "|".join(parts)
        digest = hashlib.md5(combined.encode()).hexdigest()
        return random.Random(digest)

    async def summarize_creator_rules(
        self,
        tone: str,
        hook_style: str,
        pacing: str,
        cta_style: str,
        content_pillars: list[str],
    ) -> list[str]:
        primary_pillar = content_pillars[0] if content_pillars else "core topics"
        secondary_pillar = content_pillars[1] if len(content_pillars) > 1 else "related themes"
        return [
            f"Lead with a clear problem statement, then teach with {tone.lower()} precision.",
            f"Use {hook_style.lower()} to earn attention quickly and sustain {pacing.lower()}.",
            f"Anchor scripts in {primary_pillar.lower()} and close with {cta_style.lower()}.",
            f"Bridge between {primary_pillar.lower()} and {secondary_pillar.lower()} for strategic range.",
        ]

    async def analyze_creator_dna(
        self,
        user_id: UUID,
        scripts: list[UploadedScriptOut],
    ) -> CreatorProfileOut:
        """Analyze scripts to build a creator profile.

        This mock implementation uses actual script content to derive
        differentiated profiles rather than returning static values.
        """
        all_text = " ".join((s.raw_text or "").strip() for s in scripts if s.raw_text).lower()
        script_count = len(scripts)
        word_count = len(all_text.split())

        # Derive tone from actual content signals
        tone_signals = {
            "Educational": sum(all_text.count(k) for k in ["how to", "framework", "step", "lesson", "learn"]),
            "Bold": sum(all_text.count(k) for k in ["must", "stop", "never", "truth", "wrong"]),
            "Analytical": sum(all_text.count(k) for k in ["because", "data", "metric", "system", "strategy"]),
            "Conversational": sum(all_text.count(k) for k in ["you", "let's", "here's", "imagine", "we"]),
            "Narrative": sum(all_text.count(k) for k in ["story", "when i", "once", "remember", "experience"]),
        }
        ranked_tones = sorted(tone_signals.items(), key=lambda x: x[1], reverse=True)
        active_tones = [name for name, score in ranked_tones if score > 0][:4]
        tone = ", ".join(active_tones) if active_tones else "Educational, Analytical"

        # Derive hook style
        hook_patterns: list[str] = []
        if any(t in all_text for t in ["most people", "nobody", "you're doing this wrong", "most creators"]):
            hook_patterns.append("Contrarian opener")
        if any(t in all_text for t in ["if you", "the reason", "here is why", "here's why"]):
            hook_patterns.append("Problem-first framing")
        if any(t in all_text for t in ["in 7 days", "today you will", "result", "outcome", "transform"]):
            hook_patterns.append("Outcome promise")
        if any(t in all_text for t in ["story", "when i", "once i", "last year", "i remember"]):
            hook_patterns.append("Narrative lead")
        if not hook_patterns:
            hook_patterns = ["Problem-first framing", "Outcome promise"]

        hook_style = f"{hook_patterns[0]} with {hook_patterns[1].lower()}" if len(hook_patterns) > 1 else hook_patterns[0]

        # Derive pacing
        if word_count < 500:
            pacing = "Fast delivery, high momentum"
        elif word_count > 2000:
            pacing = "Deliberate depth with longer explanatory sections"
        else:
            pacing = "Fast hook, structured depth"

        # Derive CTA style
        tactical_cta = sum(all_text.count(k) for k in ["comment", "save", "try this", "download", "template"])
        authority_cta = sum(all_text.count(k) for k in ["follow", "subscribe", "next lesson", "i will share"])
        cta_style = "Authority-led CTA with ongoing learning loop" if authority_cta > tactical_cta else "Tactical action CTA with clear immediate step"

        # Content pillars from frequency analysis
        pillar_map = {
            "Productivity systems": ["productivity", "system", "workflow", "focus", "time"],
            "Creator strategy": ["creator", "content", "brand", "positioning", "niche"],
            "Audience growth": ["audience", "growth", "retention", "reach", "engagement"],
            "Business and monetization": ["business", "offer", "revenue", "monetize", "income"],
            "Execution frameworks": ["framework", "execute", "plan", "implementation", "action"],
            "Mindset and decision making": ["mindset", "decision", "clarity", "discipline", "confidence"],
        }
        pillar_scores = [(p, sum(all_text.count(t) for t in terms)) for p, terms in pillar_map.items()]
        content_pillars = [p for p, s in sorted(pillar_scores, key=lambda x: x[1], reverse=True) if s > 0][:5]
        if not content_pillars:
            content_pillars = ["Creator strategy", "Execution frameworks"]

        # Strengths and gaps
        strategic_strengths = []
        if "Contrarian opener" in hook_patterns:
            strategic_strengths.append("Strong hooks that rapidly earn attention")
        if "Educational" in tone or "Analytical" in tone:
            strategic_strengths.append("Clear educational framing with strategic clarity")
        if "structured" in pacing.lower() or "depth" in pacing.lower():
            strategic_strengths.append("Reliable structure that supports audience trust")
        if not strategic_strengths:
            strategic_strengths = ["Consistent instructional voice"]

        opportunity_gaps = []
        if "Conversational" not in tone:
            opportunity_gaps.append("Increase conversational texture for emotional resonance")
        if "Narrative lead" not in hook_patterns:
            opportunity_gaps.append("Add story-led openings for stronger audience connection")
        if "Fast" in pacing:
            opportunity_gaps.append("Introduce mid-script pattern interrupts to sustain retention")
        if not opportunity_gaps:
            opportunity_gaps = ["Experiment with emotional storytelling contrast"]

        confidence = min(96, 58 + script_count * 5)
        if len(all_text) < 600:
            confidence = max(48, confidence - 10)

        creator_rules = await self.summarize_creator_rules(
            tone=tone, hook_style=hook_style, pacing=pacing,
            cta_style=cta_style, content_pillars=content_pillars,
        )

        return CreatorProfileOut(
            user_id=user_id,
            tone=tone,
            hook_style=hook_style,
            hook_style_patterns=hook_patterns,
            pacing=pacing,
            cta_style=cta_style,
            content_pillars=content_pillars,
            strategic_strengths=strategic_strengths,
            opportunity_gaps=opportunity_gaps,
            creator_rules_summary=creator_rules,
            confidence_score=confidence,
        )

    async def generate_ideas(
        self,
        user_id: UUID,
        creator_profile: CreatorProfileOut,
        count: int,
        goal: str | None,
    ) -> list[IdeaOut]:
        """Generate differentiated ideas based on the creator's actual profile."""
        rng = self._seed_from(str(user_id), creator_profile.tone, goal or "growth")
        formats = ["short-form", "long-form", "carousel", "thread"]
        categories = ["viral", "evergreen", "authority", "community"]
        strategic_goal = goal or "growth"
        pillar = creator_profile.content_pillars[0] if creator_profile.content_pillars else "creator strategy"
        strength = creator_profile.strategic_strengths[0] if creator_profile.strategic_strengths else "clear strategic teaching"
        gap = creator_profile.opportunity_gaps[0] if creator_profile.opportunity_gaps else "emotional storytelling"

        idea_templates = [
            (f"The 7-day {pillar.lower()} reset for creators", f"Most creators are one system away from consistent {strategic_goal}."),
            (f"Why most advice in {pillar.lower()} fails under real constraints", "Generic best practices break when context is ignored."),
            (f"The invisible {pillar.lower()} mistake that stalls audience growth", "Creators optimize output but ignore strategic compounding."),
            (f"Growth decision tree: what to post next in {pillar.lower()}", "When creators feel stuck, they need decision systems, not motivation."),
            (f"Creator scorecard: 5 metrics that predict {strategic_goal}", "Most creators track activity. Few track strategic influence."),
            (f"The {pillar.lower()} playbook top creators actually use", "Authority is earned through strategic clarity, not louder opinions."),
            (f"Before/after content teardown: from low to high retention", "One structural change can transform viewer behavior."),
            (f"3 audience questions in {pillar.lower()} that should shape your content", "If your audience asked better questions, your strategy would change today."),
            (f"From idea chaos to content machine: the weekly sprint", "A simple sprint cadence beats random posting every time."),
            (f"The retention rewrite: where your scripts lose attention", "Most drop-off happens at predictable moments creators can fix."),
            (f"Authority without arrogance: the communication framework", "High trust comes from structured confidence, not certainty theater."),
            (f"Live content audit format for creators", "Turn your audience's weak drafts into strategic wins in real time."),
        ]

        rng.shuffle(idea_templates)
        ideas: list[IdeaOut] = []
        for i in range(max(1, min(count, 20))):
            title, hook = idea_templates[i % len(idea_templates)]
            ideas.append(
                IdeaOut(
                    user_id=user_id,
                    topic_title=title,
                    hook_angle=hook,
                    why_fits_dna=f"Fits your {creator_profile.tone.split(',')[0].strip().lower()} tone and {creator_profile.hook_style.lower()}.",
                    creator_alignment_rationale=f"Uses your strength in {strength.lower()} while addressing your gap in {gap.lower()}.",
                    recommended_format=formats[i % len(formats)],
                    category=categories[i % len(categories)],
                    strategic_goal=strategic_goal,
                    strategic_value_score=rng.randint(84, 97),
                )
            )
        return ideas

    async def generate_script(
        self,
        user_id: UUID,
        idea_id: UUID,
        selected_format: str,
        make_more_viral: bool,
        make_more_authority_driven: bool,
    ) -> GeneratedScriptOut:
        style_modifier = []
        if make_more_viral:
            style_modifier.append("high-curiosity")
        if make_more_authority_driven:
            style_modifier.append("authority-forward")

        modifier_text = ", ".join(style_modifier) if style_modifier else "balanced"
        return GeneratedScriptOut(
            user_id=user_id,
            idea_id=idea_id,
            selected_format=selected_format,
            title="Creator strategy script draft",
            hook=f"Most creators stay stuck because they ignore this {modifier_text} principle.",
            body=(
                "Frame the problem, teach a simple system, and give a practical example. "
                "Close with one decisive action your audience can execute today."
            ),
            cta="Comment 'SYSTEM' and I will share the framework template.",
            structure_json={
                "sections": [
                    "Hook",
                    "Problem reframing",
                    "Framework",
                    "Example",
                    "CTA",
                ]
            },
            creator_notes=[
                "Keep authority high and examples specific.",
                "Maintain tactical clarity in each section.",
            ],
            voice_match_score=90,
            tone_match_score=90,
            hook_match_score=88,
            strategic_alignment_score=93,
            export_payload={
                "format": selected_format,
                "title": "Creator strategy script draft",
                "version": "mvp-mock-v1",
            },
            generation_status="draft",
        )

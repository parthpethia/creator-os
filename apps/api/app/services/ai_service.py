from uuid import UUID

from app.schemas.dna import CreatorProfileOut
from app.schemas.ideas import IdeaOut
from app.schemas.scripts import GeneratedScriptOut, UploadedScriptOut


class AIService:
    async def summarize_creator_rules(
        self,
        tone: str,
        hook_style: str,
        pacing: str,
        cta_style: str,
        content_pillars: list[str],
    ) -> list[str]:
        # Prompt-template-ready abstraction:
        # swap with LLM call while preserving deterministic contract.
        primary_pillar = content_pillars[0] if content_pillars else "core topics"
        return [
            f"Lead with a clear problem statement, then teach with {tone.lower()} precision.",
            f"Use {hook_style.lower()} to earn attention quickly and sustain {pacing.lower()}.",
            f"Anchor scripts in {primary_pillar.lower()} and close with {cta_style.lower()}.",
        ]

    async def analyze_creator_dna(
        self,
        user_id: UUID,
        scripts: list[UploadedScriptOut],
    ) -> CreatorProfileOut:
        script_count = len(scripts)
        confidence = min(95, 55 + script_count * 5)
        return CreatorProfileOut(
            user_id=user_id,
            tone="Educational, Bold, Analytical, Conversational",
            hook_style="Contrarian problem-first with outcome promise",
            hook_style_patterns=[
                "Contrarian opener",
                "Problem-first framing",
                "Outcome promise",
            ],
            pacing="Fast hook, structured depth",
            cta_style="Authority-led with tactical next step",
            content_pillars=[
                "Productivity systems",
                "Creator strategy",
                "Audience growth",
                "Execution frameworks",
                "Decision making",
            ],
            strategic_strengths=[
                "Strong hooks",
                "Clear educational framing",
                "Authority voice",
            ],
            opportunity_gaps=[
                "More emotional storytelling",
                "More pattern interrupts",
                "Stronger mid-script retention pacing",
            ],
            creator_rules_summary=[
                "Open with the pain point fast.",
                "Teach with a repeatable framework.",
                "Close with one decisive tactical CTA.",
            ],
            confidence_score=confidence,
        )

    async def generate_ideas(
        self,
        user_id: UUID,
        creator_profile: CreatorProfileOut,
        count: int,
        goal: str | None,
    ) -> list[IdeaOut]:
        del creator_profile
        formats = ["short-form", "long-form", "carousel", "thread"]
        categories = ["viral", "evergreen", "authority", "community"]
        strategic_goal = goal or "growth"
        ideas: list[IdeaOut] = []
        for i in range(max(1, min(count, 20))):
            ideas.append(
                IdeaOut(
                    user_id=user_id,
                    topic_title=f"Opportunity {i + 1}: Content leverage for creators",
                    hook_angle="The hidden strategy most creators miss when chasing growth.",
                    why_fits_dna="Matches your authority + tactical clarity voice profile.",
                    creator_alignment_rationale="Aligned to your educational authority and structured delivery style.",
                    recommended_format=formats[i % len(formats)],
                    category=categories[i % len(categories)],
                    strategic_goal=strategic_goal,
                    strategic_value_score=92 - (i % 8),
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

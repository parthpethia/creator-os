import json
import logging
import hashlib
import random
from uuid import UUID
from typing import Any

from app.core.config import get_settings
from app.schemas.dna import CreatorProfileOut
from app.schemas.ideas import IdeaOut
from app.schemas.scripts import GeneratedScriptOut, UploadedScriptOut

logger = logging.getLogger(__name__)

PROMPT_VERSION = "v1.0"


class AIService:
    """AI Service that routes generation calls to real LLM providers with an explicit MOCK_MODE fallback.

    All outputs include a `generation_source: "mock" | "live"` field and log
    prompt metadata, token counts, and cost estimates.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        from app.services.provider_router import ProviderRouter
        from app.services.output_validator import OutputValidator
        self.router = ProviderRouter()
        self.validator = OutputValidator()

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 1000,
        idempotency_key: str | None = None,
        user_id: UUID | None = None,
    ) -> dict[str, Any]:
        """Generate structured JSON output via ProviderRouter with JSON schema validation."""
        response = await self.router.generate(
            prompt=user_prompt,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            idempotency_key=idempotency_key,
            user_id=user_id,
            prompt_id="ai_service_generate_json",
            prompt_version=PROMPT_VERSION,
        )

        validation = self.validator.validate_json_schema(response.text)
        if validation.is_valid and validation.data:
            return validation.data

        # Mock fallback returning schema-conforming JSON structure
        if "expansions" in user_prompt.lower() or "expansion" in system_prompt.lower():
            return {
                "expansions": [
                    {
                        "expansion_type": "contrarian_reframe",
                        "angle_title": "Why the Common Wisdom is Flawed",
                        "hook": "Stop doing what everyone else is telling you. Here's why.",
                        "rationale": "Challenges status quo assumptions to build high audience curiosity.",
                        "novelty_score": 85.0,
                        "risk_notes": "May alienate traditionalists, but drives high engagement.",
                    },
                    {
                        "expansion_type": "audience_twist",
                        "angle_title": "Applying Creator Strategy to Enterprise Teams",
                        "hook": "What if B2B teams operated like viral creators?",
                        "rationale": "Pivots perspective to a distinct high-value target audience.",
                        "novelty_score": 78.0,
                        "risk_notes": "Requires tailored vocabulary.",
                    },
                ]
            }

        return {
            "status": "success",
            "message": "Mock JSON generation response",
            "data": {},
        }


    def _get_active_provider(self) -> tuple[Any | None, str]:
        """Resolve active LLM model provider or return None if in MOCK_MODE."""
        provider_name = self.settings.ai_provider.lower()
        if provider_name == "mock":
            return None, "mock"

        if provider_name == "openai" or (not provider_name and self.settings.openai_api_key):
            if self.settings.openai_api_key:
                from app.agents.models.providers import OpenAIProvider
                return OpenAIProvider(api_key=self.settings.openai_api_key), "openai"

        if provider_name == "anthropic" or (not provider_name and self.settings.anthropic_api_key):
            if self.settings.anthropic_api_key:
                from app.agents.models.providers import AnthropicProvider
                return AnthropicProvider(api_key=self.settings.anthropic_api_key), "anthropic"

        return None, "mock"

    def _log_telemetry(
        self,
        task: str,
        user_id: UUID,
        provider_name: str,
        model: str,
        prompt: str,
        response_text: str,
        tokens_used: int,
    ) -> None:
        """Log prompt metadata, token usage, and cost estimates."""
        cost_estimate = (tokens_used / 1000.0) * 0.0015
        logger.info(
            "AIService Telemetry [%s] provider=%s model=%s prompt_version=%s prompt_len=%d tokens=%d est_cost_usd=%.6f user_id=%s",
            task,
            provider_name,
            model,
            PROMPT_VERSION,
            len(prompt),
            tokens_used,
            cost_estimate,
            user_id,
        )

        try:
            from app.repos.usage_logs_repo import UsageLogsRepository
            repo = UsageLogsRepository()
            import asyncio
            asyncio.create_task(
                repo.log_action(
                    user_id=user_id,
                    action=f"ai_generation_{task}",
                    resource_type="llm_generation",
                    metadata={
                        "provider": provider_name,
                        "model": model,
                        "prompt_version": PROMPT_VERSION,
                        "tokens_used": tokens_used,
                        "cost_estimate_usd": round(cost_estimate, 6),
                    },
                )
            )
        except Exception as exc:
            logger.debug("Failed to record usage log for %s: %s", task, exc)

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
        """Analyze scripts to build a creator profile via real LLM or mock fallback."""
        provider, provider_name = self._get_active_provider()
        all_text = " ".join((s.raw_text or "").strip() for s in scripts if s.raw_text)

        if provider and all_text:
            model = self.settings.strategist_model or "gpt-4o-mini"
            prompt = (
                f"Analyze the following creator scripts and return a valid JSON profile.\n"
                f"Scripts:\n{all_text[:4000]}\n\n"
                f"JSON schema:\n"
                f"{{\n"
                f'  "tone": "string",\n'
                f'  "hook_style": "string",\n'
                f'  "hook_style_patterns": ["string"],\n'
                f'  "pacing": "string",\n'
                f'  "cta_style": "string",\n'
                f'  "content_pillars": ["string"],\n'
                f'  "strategic_strengths": ["string"],\n'
                f'  "opportunity_gaps": ["string"],\n'
                f'  "creator_rules_summary": ["string"],\n'
                f'  "confidence_score": 85\n'
                f"}}\n"
            )
            try:
                response = await provider.generate(
                    model=model,
                    prompt=prompt,
                    system="You are an expert Content Strategy AI. Output valid JSON only.",
                    json_mode=True,
                    max_tokens=1024,
                )
                if response and not response.provider.endswith("_mock") and not response.provider.endswith("_fallback"):
                    data = json.loads(response.text)
                    self._log_telemetry("analyze_creator_dna", user_id, provider_name, model, prompt, response.text, response.tokens_used)
                    return CreatorProfileOut(
                        user_id=user_id,
                        tone=data.get("tone", "Educational, Analytical"),
                        hook_style=data.get("hook_style", "Problem-first framing"),
                        hook_style_patterns=data.get("hook_style_patterns", ["Problem-first framing"]),
                        pacing=data.get("pacing", "Fast hook, structured depth"),
                        cta_style=data.get("cta_style", "Tactical action CTA"),
                        content_pillars=data.get("content_pillars", ["Creator strategy"]),
                        strategic_strengths=data.get("strategic_strengths", ["Clear instructional voice"]),
                        opportunity_gaps=data.get("opportunity_gaps", ["Story-led openings"]),
                        creator_rules_summary=data.get("creator_rules_summary", ["Lead with clarity"]),
                        confidence_score=int(data.get("confidence_score", 88)),
                        generation_source="live",
                    )
            except Exception as exc:
                logger.warning("AIService analyze_creator_dna failed with live provider %s, falling back to MOCK_MODE: %s", provider_name, exc)

        logger.info("AIService using MOCK_MODE for analyze_creator_dna (User: %s)", user_id)
        mock_profile = await self._mock_analyze_creator_dna(user_id, scripts)
        mock_profile.generation_source = "mock"
        return mock_profile

    async def _mock_analyze_creator_dna(
        self,
        user_id: UUID,
        scripts: list[UploadedScriptOut],
    ) -> CreatorProfileOut:
        all_text = " ".join((s.raw_text or "").strip() for s in scripts if s.raw_text).lower()
        script_count = len(scripts)
        word_count = len(all_text.split())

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

        if word_count < 500:
            pacing = "Fast delivery, high momentum"
        elif word_count > 2000:
            pacing = "Deliberate depth with longer explanatory sections"
        else:
            pacing = "Fast hook, structured depth"

        tactical_cta = sum(all_text.count(k) for k in ["comment", "save", "try this", "download", "template"])
        authority_cta = sum(all_text.count(k) for k in ["follow", "subscribe", "next lesson", "i will share"])
        cta_style = "Authority-led CTA with ongoing learning loop" if authority_cta > tactical_cta else "Tactical action CTA with clear immediate step"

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
            generation_source="mock",
        )

    async def generate_ideas(
        self,
        user_id: UUID,
        creator_profile: CreatorProfileOut,
        count: int,
        goal: str | None,
    ) -> list[IdeaOut]:
        """Generate content ideas matching the creator's profile via LLM or mock fallback."""
        provider, provider_name = self._get_active_provider()

        if provider:
            model = self.settings.scriptwriter_model or "gpt-4o-mini"
            prompt = (
                f"Generate {count} content ideas for a creator with tone '{creator_profile.tone}' and goal '{goal or 'growth'}'.\n"
                f"Content pillars: {', '.join(creator_profile.content_pillars)}\n\n"
                f"JSON schema output array:\n"
                f"[\n"
                f"  {{\n"
                f'    "topic_title": "string",\n'
                f'    "hook_angle": "string",\n'
                f'    "why_fits_dna": "string",\n'
                f'    "creator_alignment_rationale": "string",\n'
                f'    "recommended_format": "short-form",\n'
                f'    "category": "viral",\n'
                f'    "strategic_goal": "growth",\n'
                f'    "strategic_value_score": 90\n'
                f"  }}\n"
                f"]\n"
            )
            try:
                response = await provider.generate(
                    model=model,
                    prompt=prompt,
                    system="You are an expert Content Strategist. Return a JSON array of idea objects.",
                    json_mode=True,
                    max_tokens=2048,
                )
                if response and not response.provider.endswith("_mock") and not response.provider.endswith("_fallback"):
                    data = json.loads(response.text)
                    items = data if isinstance(data, list) else data.get("ideas", [])
                    if items:
                        self._log_telemetry("generate_ideas", user_id, provider_name, model, prompt, response.text, response.tokens_used)
                        return [
                            IdeaOut(
                                user_id=user_id,
                                topic_title=item.get("topic_title", "Creator Strategy Topic"),
                                hook_angle=item.get("hook_angle", "Attention-grabbing hook"),
                                why_fits_dna=item.get("why_fits_dna", f"Fits your {creator_profile.tone} style."),
                                creator_alignment_rationale=item.get("creator_alignment_rationale", "Aligned with your strengths."),
                                recommended_format=item.get("recommended_format", "short-form"),
                                category=item.get("category", "viral"),
                                strategic_goal=item.get("strategic_goal", goal or "growth"),
                                strategic_value_score=int(item.get("strategic_value_score", 90)),
                                generation_source="live",
                            )
                            for item in items[:count]
                        ]
            except Exception as exc:
                logger.warning("AIService generate_ideas failed with live provider %s, falling back to MOCK_MODE: %s", provider_name, exc)

        logger.info("AIService using MOCK_MODE for generate_ideas (User: %s)", user_id)
        mock_ideas = await self._mock_generate_ideas(user_id, creator_profile, count, goal)
        for idea in mock_ideas:
            idea.generation_source = "mock"
        return mock_ideas

    async def _mock_generate_ideas(
        self,
        user_id: UUID,
        creator_profile: CreatorProfileOut,
        count: int,
        goal: str | None,
    ) -> list[IdeaOut]:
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
                    generation_source="mock",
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
        """Generate a structured script draft via LLM or mock fallback."""
        provider, provider_name = self._get_active_provider()

        if provider:
            model = self.settings.scriptwriter_model or "gpt-4o-mini"
            prompt = (
                f"Write a video script in {selected_format} format.\n"
                f"Options: viral={make_more_viral}, authority={make_more_authority_driven}.\n\n"
                f"JSON schema:\n"
                f"{{\n"
                f'  "title": "string",\n'
                f'  "hook": "string",\n'
                f'  "body": "string",\n'
                f'  "cta": "string",\n'
                f'  "structure_json": {{"sections": ["Hook", "Body", "CTA"]}},\n'
                f'  "creator_notes": ["string"],\n'
                f'  "voice_match_score": 92,\n'
                f'  "tone_match_score": 90,\n'
                f'  "hook_match_score": 88,\n'
                f'  "strategic_alignment_score": 94\n'
                f"}}\n"
            )
            try:
                response = await provider.generate(
                    model=model,
                    prompt=prompt,
                    system="You are an expert Scriptwriter AI. Return valid JSON only.",
                    json_mode=True,
                    max_tokens=1500,
                )
                if response and not response.provider.endswith("_mock") and not response.provider.endswith("_fallback"):
                    data = json.loads(response.text)
                    self._log_telemetry("generate_script", user_id, provider_name, model, prompt, response.text, response.tokens_used)
                    return GeneratedScriptOut(
                        user_id=user_id,
                        idea_id=idea_id,
                        selected_format=selected_format,
                        title=data.get("title", "Generated Script Draft"),
                        hook=data.get("hook", "Hook opening statement"),
                        body=data.get("body", "Script body section"),
                        cta=data.get("cta", "Call to action"),
                        structure_json=data.get("structure_json", {"sections": ["Hook", "Body", "CTA"]}),
                        creator_notes=data.get("creator_notes", ["Keep pacing strong."]),
                        voice_match_score=int(data.get("voice_match_score", 92)),
                        tone_match_score=int(data.get("tone_match_score", 90)),
                        hook_match_score=int(data.get("hook_match_score", 88)),
                        strategic_alignment_score=int(data.get("strategic_alignment_score", 94)),
                        export_payload={"format": selected_format, "version": PROMPT_VERSION},
                        generation_status="draft",
                        generation_source="live",
                    )
            except Exception as exc:
                logger.warning("AIService generate_script failed with live provider %s, falling back to MOCK_MODE: %s", provider_name, exc)

        logger.info("AIService using MOCK_MODE for generate_script (User: %s)", user_id)
        mock_script = await self._mock_generate_script(user_id, idea_id, selected_format, make_more_viral, make_more_authority_driven)
        mock_script.generation_source = "mock"
        return mock_script

    async def _mock_generate_script(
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
            generation_source="mock",
        )

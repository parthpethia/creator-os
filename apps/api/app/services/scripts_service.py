from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any
from uuid import UUID

from fastapi import HTTPException, status

from app.core.config import Settings
from app.repos.creator_profiles_repo import CreatorProfilesRepository
from app.repos.generated_scripts_repo import GeneratedScriptsRepository
from app.repos.ideas_repo import IdeasRepository
from app.repos.scripts_repo import ScriptsRepository
from app.schemas.audience import AudienceResonanceContext
from app.schemas.dna import CreatorProfileOut
from app.schemas.ideas import IdeaOut
from app.schemas.scripts import (
    GeneratedScriptOut,
    ScriptGenerateRequest,
    ScriptUploadItemIn,
    UploadedScriptOut,
    ScriptUpdateRequest,
    SectionRewriteRequest,
    SectionRewriteResponse,
    ScriptAuditResponse,
    ScriptAuditIssue,
    ScriptAuditRecommendation,
)
from app.schemas.voice import VoiceContext
from app.schemas.performance import PerformanceContext
from app.services.voice_retrieval_service import VoiceRetrievalService

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from app.services.audience_engine import AudienceEngine
    from app.services.performance_engine import PerformanceEngine


class ScriptsService:
    def __init__(
        self,
        scripts_repo: ScriptsRepository,
        creator_profiles_repo: CreatorProfilesRepository,
        ideas_repo: IdeasRepository,
        generated_scripts_repo: GeneratedScriptsRepository,
        voice_retrieval_service: VoiceRetrievalService | None = None,
        audience_engine: AudienceEngine | None = None,
        performance_engine: PerformanceEngine | None = None,
        ai_service: Any | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.scripts_repo = scripts_repo
        self.creator_profiles_repo = creator_profiles_repo
        self.ideas_repo = ideas_repo
        self.generated_scripts_repo = generated_scripts_repo
        self.voice_retrieval_service = voice_retrieval_service
        self.audience_engine = audience_engine
        self.performance_engine = performance_engine
        self.ai_service = ai_service
        self.settings = settings

    MAX_SCRIPTS_PER_REQUEST = 50
    MAX_SCRIPT_TEXT_LENGTH = 100_000  # ~100KB per script

    async def upload_scripts(self, user_id: UUID, items: list[ScriptUploadItemIn]) -> list[UploadedScriptOut]:
        if not items:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one script is required.",
            )
        if len(items) > self.MAX_SCRIPTS_PER_REQUEST:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Maximum {self.MAX_SCRIPTS_PER_REQUEST} scripts per upload.",
            )
        for item in items:
            if item.raw_text and len(item.raw_text) > self.MAX_SCRIPT_TEXT_LENGTH:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Script text exceeds maximum length of {self.MAX_SCRIPT_TEXT_LENGTH} characters.",
                )

        scripts = [
            UploadedScriptOut(
                user_id=user_id,
                source_type=item.source_type,
                file_name=item.file_name,
                file_type=item.file_type,
                storage_path=item.storage_path,
                raw_text=item.raw_text,
                script_word_count=len((item.raw_text or "").split()),
            )
            for item in items
        ]
        return await self.scripts_repo.create_many(user_id=user_id, scripts=scripts)

    def _style_modifiers(self, request: ScriptGenerateRequest) -> str:
        modifiers: list[str] = []
        if request.make_more_viral:
            modifiers.append("high-curiosity")
        if request.make_more_authority_driven:
            modifiers.append("authority-forward")
        return ", ".join(modifiers) if modifiers else "balanced"

    def _build_creator_notes(self, profile: CreatorProfileOut, idea: IdeaOut, mode: str) -> list[str]:
        strength = profile.strategic_strengths[0] if profile.strategic_strengths else "clear strategic teaching"
        pillar = profile.content_pillars[0] if profile.content_pillars else "creator strategy"
        return [
            f"Lead with {profile.hook_style.lower()} to stay consistent with your strongest pattern.",
            f"Anchor examples in {pillar.lower()} to reinforce creator trust.",
            f"Preserve your strength: {strength.lower()}.",
            f"Current generation mode: {mode}.",
            f"Strategic goal for this script: {idea.strategic_goal}.",
        ]

    def _build_scores(self, profile: CreatorProfileOut, request: ScriptGenerateRequest) -> tuple[int, int, int, int]:
        base = min(95, max(72, profile.confidence_score))
        viral_bonus = 4 if request.make_more_viral else 0
        authority_bonus = 5 if request.make_more_authority_driven else 0
        voice_match = min(98, base + authority_bonus)
        tone_match = min(98, base + 1 + authority_bonus)
        hook_match = min(97, base + viral_bonus)
        strategic_alignment = min(99, base + 2 + max(viral_bonus, authority_bonus))
        return voice_match, tone_match, hook_match, strategic_alignment

    def _apply_voice_influence(
        self,
        hook: str,
        cta: str,
        voice_ctx: VoiceContext | None,
        idea: IdeaOut,
        mode: str,
    ) -> tuple[str, str]:
        """Bias hook and CTA based on voice context patterns.

        Primary pattern drives hook structure.
        Secondary pattern influences CTA as a subtle modifier.
        """
        if not voice_ctx or voice_ctx.retrieval_strength == "disabled":
            return hook, cta

        primary = voice_ctx.primary_pattern
        secondary = voice_ctx.secondary_pattern

        # Hook influence from primary pattern.
        if primary == "question":
            hook = f"What if {idea.hook_angle.lower()}? ({mode})"
        elif primary == "contrarian":
            hook = f"Stop believing {idea.hook_angle.lower()}. ({mode})"
        elif primary == "listicle":
            hook = f"3 ways to master {idea.hook_angle.lower()} ({mode})"
        elif primary == "story":
            hook = f"When I first learned {idea.hook_angle.lower()}... ({mode})"

        # CTA influence from secondary (or primary if no secondary).
        cta_pattern = secondary or primary
        if cta_pattern == "comment_cta":
            cta = f"Comment 'PLAN' if you want the {idea.recommended_format} template."
        elif cta_pattern == "save_cta":
            cta = f"Save this {idea.recommended_format} for when you need it."
        elif cta_pattern == "authority_cta":
            cta = f"Follow for more {idea.category} strategy."

        return hook, cta

    def _apply_performance_influence(
        self,
        hook: str,
        cta: str,
        perf_ctx: PerformanceContext | None,
        idea: IdeaOut,
    ) -> tuple[str, str]:
        """Bias hook and CTA based on performance intelligence patterns."""
        if not perf_ctx or perf_ctx.insufficient_data:
            return hook, cta

        best_pattern = perf_ctx.best_performing_hook

        if "Question" in best_pattern or "question" in best_pattern.lower():
            hook = f"What if {idea.hook_angle.lower()}?"
        elif "Contrarian" in best_pattern or "contrarian" in best_pattern.lower():
            hook = f"Stop believing {idea.hook_angle.lower()}."
        elif "Listicle" in best_pattern or "listicle" in best_pattern.lower():
            hook = f"3 ways to master {idea.hook_angle.lower()}"

        return hook, cta

    def generate_short_form_script(
        self,
        profile: CreatorProfileOut,
        idea: IdeaOut,
        request: ScriptGenerateRequest,
        voice_ctx: VoiceContext | None = None,
    ) -> tuple[str, str, str, dict[str, list[str]]]:
        mode = self._style_modifiers(request)
        hook = f"{idea.hook_angle} ({mode})"
        pillar = profile.content_pillars[0] if profile.content_pillars else "creator strategy"
        body = (
            f"Context: Most creators approach {pillar.lower()} backwards. "
            f"Value: Here is the 3-part framework that solves this. "
            f"Proof: How top accounts implement this without burning out. "
            f"Payoff: Double your consistency while cutting workflow time in half."
        )
        cta = f"Comment 'PLAYBOOK' and I will send you the {pillar.lower()} blueprint."
        hook, cta = self._apply_voice_influence(hook, cta, voice_ctx, idea, mode)

        # Instagram 6-part Reel Architecture: Hook -> Context -> Value -> Proof -> Payoff -> CTA
        structure = {
            "hook": [hook],
            "context": [f"Frame the core bottleneck in {pillar.lower()} in 3-5 seconds."],
            "value": [
                "Step 1: The underlying mechanism",
                "Step 2: The tactical execution step",
                "Step 3: The key adjustment that protects retention",
            ],
            "proof": ["Benchmark outcome or before/after metrics."],
            "payoff": ["The immediate transformation unlocked by this shift."],
            "cta": [cta],
            "visual_direction": [
                "Vertical 9:16 talking head with dynamic word-by-word kinetic captions",
                "B-roll screen recording overlay demonstrating Step 2",
                "Cut to clean framework graphic checklist",
                "Fast transition to proof screenshot with highlighted metric",
            ],
            "body": [
                "Problem statement",
                "3-step framework",
                "Execution example",
            ],
            "b_roll": [
                "Dashboard close-up",
                "Framework checklist overlay",
                "Before/after script snippets",
            ],
        }
        return hook, body, cta, structure

    def generate_long_form_script(
        self,
        profile: CreatorProfileOut,
        idea: IdeaOut,
        request: ScriptGenerateRequest,
        voice_ctx: VoiceContext | None = None,
    ) -> tuple[str, str, str, dict[str, list[str]]]:
        mode = self._style_modifiers(request)
        hook = f"{idea.hook_angle} Build this into your strategy now. ({mode})"
        body = (
            "Intro with context and stakes. Expand into three strategic segments with examples. "
            "Use a story arc that moves from friction to framework to execution."
        )
        cta = f"Subscribe for the next breakdown in {profile.content_pillars[0]} strategy."
        hook, cta = self._apply_voice_influence(hook, cta, voice_ctx, idea, mode)
        structure = {
            "hook": [hook],
            "intro": [
                "Name creator pain",
                "State transformation promise",
            ],
            "main_segments": [
                "Segment 1: Diagnose current mistake",
                "Segment 2: Strategic reframing",
                "Segment 3: Execution framework",
            ],
            "story_arc": [
                "Old pattern",
                "Turning point",
                "New operating system",
            ],
            "cta": [cta],
        }
        return hook, body, cta, structure

    def generate_carousel_script(
        self,
        profile: CreatorProfileOut,
        idea: IdeaOut,
        request: ScriptGenerateRequest,
        voice_ctx: VoiceContext | None = None,
    ) -> tuple[str, str, str, dict[str, list[str]]]:
        mode = self._style_modifiers(request)
        hook = f"{idea.topic_title}: the creator playbook ({mode})"
        pillar = profile.content_pillars[0] if profile.content_pillars else "creator strategy"
        body = f"7-slide Instagram Carousel sequence optimized for saves and shares in {pillar.lower()}."
        cta = f"Save this carousel for reference when building your next {pillar.lower()} piece."
        hook, cta = self._apply_voice_influence(hook, cta, voice_ctx, idea, mode)
        structure = {
            "slides": [
                f"Slide 1: Bold Cover Hook - {idea.hook_angle}",
                f"Slide 2: Core Tension - Why standard advice in {pillar.lower()} fails",
                "Slide 3: Principle 1 - The fundamental shift",
                "Slide 4: Principle 2 - The execution blueprint",
                "Slide 5: Principle 3 - Tactical checklist & guardrails",
                "Slide 6: Pitfall - The common mistake that ruins reach",
                "Slide 7: Save & Share CTA - Summary and next action",
            ]
        }
        return hook, body, cta, structure

    def generate_thread_script(
        self,
        profile: CreatorProfileOut,
        idea: IdeaOut,
        request: ScriptGenerateRequest,
        voice_ctx: VoiceContext | None = None,
    ) -> tuple[str, str, str, dict[str, list[str]]]:
        mode = self._style_modifiers(request)
        hook = f"{idea.hook_angle} Thread: how creators can execute this this week. ({mode})"
        body = "Thread sequence with contrarian opener, framework posts, and authority CTA."
        cta = f"Reply 'THREAD' and I will share the implementation checklist for {profile.content_pillars[0]}."
        hook, cta = self._apply_voice_influence(hook, cta, voice_ctx, idea, mode)
        structure = {
            "posts": [
                "Post 1: Contrarian opener",
                "Post 2: Problem diagnosis",
                "Post 3: Strategic reframe",
                "Post 4: 3-step playbook",
                "Post 5: Example outcome",
                "Post 6: CTA",
            ]
        }
        return hook, body, cta, structure

    async def _resolve_idea(self, user_id: UUID, idea_id: UUID) -> IdeaOut:
        ideas = await self.ideas_repo.list_by_user(user_id=user_id)
        s_idea_id = str(idea_id)
        for idea in ideas:
            if str(idea.id) == s_idea_id:
                return idea
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected idea not found for user",
        )


    async def generate_script(self, user_id: UUID, request: ScriptGenerateRequest) -> GeneratedScriptOut:
        profile = await self.creator_profiles_repo.get_by_user(user_id=user_id)
        if not profile:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Creator profile not found. Run DNA analysis first.",
            )
        idea = await self._resolve_idea(user_id=user_id, idea_id=request.idea_id)

        # --- Sprint 4: Resolve voice context (A/B override logic) ---
        voice_ctx: VoiceContext | None = None
        voice_enabled = self._resolve_voice_enabled(request)

        if voice_enabled and self.voice_retrieval_service:
            try:
                topic_text = f"{idea.topic_title} {idea.hook_angle}"
                voice_ctx = await self.voice_retrieval_service.retrieve_voice_context(
                    user_id=user_id,
                    topic_text=topic_text,
                )
            except Exception:
                voice_ctx = VoiceContext(retrieval_strength="disabled", voice_disabled_reason="retrieval_error")

        elif not voice_enabled:
            # A/B override off — build disabled context for observability.
            voice_ctx = VoiceContext(
                retrieval_strength="disabled",
                voice_disabled_reason="ab_override_off",
                voice_context_enabled=False,
            )

        # --- Sprint 5: Resolve audience resonance context ---
        audience_ctx = AudienceResonanceContext()
        use_audience = request.use_audience_context if request.use_audience_context is not None else True
        if use_audience and self.audience_engine:
            try:
                persona = await self.audience_engine.get_latest(user_id=user_id)
                audience_ctx = self.audience_engine.build_resonance_context(persona)
            except Exception:
                pass  # Graceful degradation — no audience = current behavior.

        # --- Sprint 6: Resolve performance context ---
        perf_ctx = PerformanceContext()
        use_performance = request.use_performance_context if request.use_performance_context is not None else True
        if use_performance and self.performance_engine:
            try:
                perf_ctx = await self.performance_engine.get_performance_context(user_id=user_id)
            except Exception:
                pass


        selected = request.selected_format.strip().lower()
        if selected not in {"short-form", "long-form", "carousel", "thread"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported format. Use short-form, long-form, carousel, or thread.",
            )

        variant_strategy = "Creator DNA (Authentic voice and pillar-led)"
        if request.make_more_viral:
            variant_strategy = "Viral Hook (High curiosity, pattern interrupt, fast pacing)"
        elif request.make_more_authority_driven:
            variant_strategy = "Contrarian / Authority (Diagnostic framework, counter-intuitive insight, high credibility)"

        ai_output = None
        if self.ai_service and hasattr(self.ai_service, "generate_script_content"):
            try:
                ai_output = await self.ai_service.generate_script_content(
                    user_id=user_id,
                    profile=profile,
                    idea=idea,
                    selected_format=selected,
                    variant_strategy=variant_strategy,
                    voice_ctx=voice_ctx,
                    audience_ctx=audience_ctx,
                    perf_ctx=perf_ctx,
                )
            except Exception as exc:
                logger.error("Error generating script with ai_service: %s", exc)
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=f"AI provider generation failed: {exc}",
                ) from exc

        if ai_output:
            hook = ai_output["hook"]
            body = ai_output["body"]
            cta = ai_output["cta"]
            structure = ai_output["structure"]
            mode = self._style_modifiers(request)
            creator_notes = ai_output.get("creator_notes", self._build_creator_notes(profile=profile, idea=idea, mode=mode))
            voice_match = ai_output.get("voice_match_score", 90)
            tone_match = ai_output.get("tone_match_score", 90)
            hook_match = ai_output.get("hook_match_score", 88)
            strategic_alignment = ai_output.get("strategic_alignment_score", 93)
            gen_source = ai_output.get("generation_source", "live")
        else:
            if selected == "short-form":
                hook, body, cta, structure = self.generate_short_form_script(profile=profile, idea=idea, request=request, voice_ctx=voice_ctx)
            elif selected == "long-form":
                hook, body, cta, structure = self.generate_long_form_script(profile=profile, idea=idea, request=request, voice_ctx=voice_ctx)
            elif selected == "carousel":
                hook, body, cta, structure = self.generate_carousel_script(profile=profile, idea=idea, request=request, voice_ctx=voice_ctx)
            else:
                hook, body, cta, structure = self.generate_thread_script(profile=profile, idea=idea, request=request, voice_ctx=voice_ctx)
            hook, cta = self._apply_performance_influence(hook, cta, perf_ctx, idea)
            mode = self._style_modifiers(request)
            creator_notes = self._build_creator_notes(profile=profile, idea=idea, mode=mode)
            voice_match, tone_match, hook_match, strategic_alignment = self._build_scores(profile=profile, request=request)
            gen_source = "mock"

        # --- Sprint 4: Populate voice intelligence metadata ---
        vc = voice_ctx or VoiceContext()

        generated = GeneratedScriptOut(
            user_id=user_id,
            idea_id=idea.id,
            selected_format=selected,
            title=idea.topic_title,
            hook=hook,
            body=body,
            cta=cta,
            structure_json=structure,
            creator_notes=creator_notes,
            voice_match_score=voice_match,
            tone_match_score=tone_match,
            hook_match_score=hook_match,
            strategic_alignment_score=strategic_alignment,
            export_payload={
                "title": idea.topic_title,
                "format": selected,
                "goal": idea.strategic_goal,
                "category": idea.category,
                "mode": mode,
                "version": "creatoros-mvp-script-v1",
            },
            generation_status="draft",
            generation_source=gen_source,
            # Sprint 4: Voice intelligence metadata
            voice_confidence_used=vc.voice_confidence_used,
            prior_script_count=vc.prior_script_count,
            retrieved_chunk_count=vc.retrieved_chunk_count,
            dominant_tone_used=vc.dominant_tone,
            top_patterns_used=vc.top_patterns,
            voice_context_enabled=vc.voice_context_enabled,
            retrieval_strength=vc.retrieval_strength,
            voice_disabled_reason=vc.voice_disabled_reason,
            # Sprint 5: Audience resonance metadata
            audience_sophistication=audience_ctx.sophistication_level,
            audience_resonance_themes=audience_ctx.resonance_themes,
            audience_cta_recommendation=audience_ctx.cta_recommendation,
            audience_confidence=audience_ctx.audience_confidence,
            # Sprint 6: Performance intelligence
            performance_confidence=perf_ctx.performance_confidence,
            best_performing_pattern_used=perf_ctx.best_performing_hook,
        )
        return await self.generated_scripts_repo.create(user_id=user_id, script=generated)

    def _resolve_voice_enabled(self, request: ScriptGenerateRequest) -> bool:
        """Resolve whether voice context is enabled for this request.

        Per-request override takes precedence over env default.
        """
        if request.use_voice_context is not None:
            return request.use_voice_context
        if self.settings:
            return self.settings.use_voice_context
        return True

    async def get_latest_script(self, user_id: UUID) -> GeneratedScriptOut | None:
        recent = await self.generated_scripts_repo.list_latest_by_user(user_id=user_id, limit=10)
        if not recent:
            return None
        for script in recent:
            if script.generation_status == "draft":
                return script
        return recent[0]

    async def save_draft(self, user_id: UUID, script: GeneratedScriptOut) -> GeneratedScriptOut:
        # Enforce ownership at service boundary before persistence.
        script.user_id = user_id
        script.generation_status = "draft"
        return await self.generated_scripts_repo.save_draft(user_id=user_id, script=script)

    async def publish_script(self, user_id: UUID, script_id: UUID) -> GeneratedScriptOut:
        return await self.generated_scripts_repo.publish(user_id=user_id, script_id=script_id)

    async def get_by_id(self, user_id: UUID, script_id: UUID) -> GeneratedScriptOut:
        script = await self.generated_scripts_repo.get_by_id(script_id=script_id, user_id=user_id)
        if not script:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Script {script_id} not found.",
            )
        return script

    async def update_script(self, user_id: UUID, script_id: UUID, req: ScriptUpdateRequest) -> GeneratedScriptOut:
        script = await self.get_by_id(user_id=user_id, script_id=script_id)
        if req.title is not None:
            script.title = req.title
        if req.hook is not None:
            script.hook = req.hook
        if req.body is not None:
            script.body = req.body
        if req.cta is not None:
            script.cta = req.cta
        if req.structure_json is not None:
            script.structure_json = req.structure_json

        return await self.generated_scripts_repo.save_draft(user_id=user_id, script=script)

    async def rewrite_section(self, user_id: UUID, req: SectionRewriteRequest) -> SectionRewriteResponse:
        profile = await self.creator_profiles_repo.get_by_user(user_id=user_id)
        if not profile:
            profile = CreatorProfileOut(
                user_id=user_id,
                tone="Educational, Direct",
                hook_style="Pattern interrupt",
                hook_style_patterns=["Problem-first"],
                pacing="Fast-paced",
                cta_style="Tactical",
                content_pillars=["Strategy"],
                strategic_strengths=["Clarity"],
                opportunity_gaps=[],
                creator_rules_summary=["Be concise and authentic"],
                confidence_score=85,
            )

        if not self.ai_service or not hasattr(self.ai_service, "rewrite_section"):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="AI service is not configured for section rewrites.",
            )

        try:
            res = await self.ai_service.rewrite_section(
                user_id=user_id,
                section=req.section,
                current_text=req.current_text,
                instruction=req.instruction,
                profile=profile,
            )
            return SectionRewriteResponse(
                section=req.section,
                rewritten_text=res.get("rewritten_text", req.current_text),
                alternatives=res.get("alternatives", []),
                explanation=res.get("explanation", ""),
            )
        except Exception as exc:
            logger.error("Error in rewrite_section: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"AI provider rewrite failed: {exc}",
            ) from exc

    async def audit_script(self, user_id: UUID, script_id: UUID) -> ScriptAuditResponse:
        script = await self.get_by_id(user_id=user_id, script_id=script_id)
        profile = await self.creator_profiles_repo.get_by_user(user_id=user_id)
        if not profile:
            profile = CreatorProfileOut(
                user_id=user_id,
                tone="Educational, Direct",
                hook_style="Pattern interrupt",
                hook_style_patterns=["Problem-first"],
                pacing="Fast-paced",
                cta_style="Tactical",
                content_pillars=["Strategy"],
                strategic_strengths=["Clarity"],
                opportunity_gaps=[],
                creator_rules_summary=["Be concise and authentic"],
                confidence_score=85,
            )

        if not self.ai_service or not hasattr(self.ai_service, "audit_script"):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="AI service is not configured for script auditing.",
            )

        try:
            res = await self.ai_service.audit_script(
                user_id=user_id,
                script=script,
                profile=profile,
            )
            issues = [
                ScriptAuditIssue(
                    section=item.get("section", "hook"),
                    issue=item.get("issue", "Issue identified"),
                    severity=item.get("severity", "medium"),
                )
                for item in res.get("issues", [])
            ]
            recommendations = [
                ScriptAuditRecommendation(
                    id=item.get("id", f"rec_{i}"),
                    target_section=item.get("target_section", "hook"),
                    actionable_fix=item.get("actionable_fix", "Improve clarity"),
                    proposed_text=item.get("proposed_text", ""),
                )
                for i, item in enumerate(res.get("recommendations", []))
            ]
            return ScriptAuditResponse(
                overall_score=int(res.get("overall_score", 85)),
                hook_score=int(res.get("hook_score", 88)),
                retention_risk=str(res.get("retention_risk", "low")),
                dna_fidelity=int(res.get("dna_fidelity", 90)),
                clarity_score=int(res.get("clarity_score", 85)),
                cta_score=int(res.get("cta_score", 82)),
                issues=issues,
                recommendations=recommendations,
            )
        except Exception as exc:
            logger.error("Error in audit_script: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"AI provider script audit failed: {exc}",
            ) from exc

    async def list_by_user(self, user_id: UUID, status: str | None = None) -> list[GeneratedScriptOut]:
        scripts = await self.generated_scripts_repo.list_latest_by_user(user_id=user_id, limit=50)
        if status:
            norm = status.lower()
            if norm == "published":
                return [s for s in scripts if s.is_published]
            elif norm == "drafts":
                return [s for s in scripts if not s.is_published]
        return scripts


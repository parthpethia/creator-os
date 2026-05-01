from uuid import UUID

from fastapi import HTTPException, status

from app.repos.creator_profiles_repo import CreatorProfilesRepository
from app.repos.generated_scripts_repo import GeneratedScriptsRepository
from app.repos.ideas_repo import IdeasRepository
from app.repos.scripts_repo import ScriptsRepository
from app.schemas.dna import CreatorProfileOut
from app.schemas.ideas import IdeaOut
from app.schemas.scripts import (
    GeneratedScriptOut,
    ScriptGenerateRequest,
    ScriptUploadItemIn,
    UploadedScriptOut,
)


class ScriptsService:
    def __init__(
        self,
        scripts_repo: ScriptsRepository,
        creator_profiles_repo: CreatorProfilesRepository,
        ideas_repo: IdeasRepository,
        generated_scripts_repo: GeneratedScriptsRepository,
    ) -> None:
        self.scripts_repo = scripts_repo
        self.creator_profiles_repo = creator_profiles_repo
        self.ideas_repo = ideas_repo
        self.generated_scripts_repo = generated_scripts_repo

    async def upload_scripts(self, user_id: UUID, items: list[ScriptUploadItemIn]) -> list[UploadedScriptOut]:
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

    def generate_short_form_script(
        self,
        profile: CreatorProfileOut,
        idea: IdeaOut,
        request: ScriptGenerateRequest,
    ) -> tuple[str, str, str, dict[str, list[str]]]:
        mode = self._style_modifiers(request)
        hook = f"{idea.hook_angle} ({mode})"
        body = (
            f"Frame the core problem in one line. Teach a 3-step {profile.content_pillars[0].lower()} framework. "
            "End with one practical shift creators can execute today."
        )
        cta = f"Comment 'PLAN' if you want the {idea.recommended_format} template."
        structure = {
            "hook": [hook],
            "body": [
                "Problem statement",
                "3-step framework",
                "Execution example",
            ],
            "cta": [cta],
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
    ) -> tuple[str, str, str, dict[str, list[str]]]:
        mode = self._style_modifiers(request)
        hook = f"{idea.hook_angle} Build this into your strategy now. ({mode})"
        body = (
            "Intro with context and stakes. Expand into three strategic segments with examples. "
            "Use a story arc that moves from friction to framework to execution."
        )
        cta = f"Subscribe for the next breakdown in {profile.content_pillars[0]} strategy."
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
    ) -> tuple[str, str, str, dict[str, list[str]]]:
        mode = self._style_modifiers(request)
        hook = f"{idea.topic_title}: the creator playbook ({mode})"
        body = "Carousel-style strategic sequence optimized for saves and shares."
        cta = "Save this carousel and apply slide 3 today."
        structure = {
            "slides": [
                f"Slide 1: Hook - {idea.hook_angle}",
                "Slide 2: Why most creators fail",
                f"Slide 3: Core framework from {profile.content_pillars[0]}",
                "Slide 4: Example transformation",
                "Slide 5: Tactical checklist",
                "Slide 6: Common mistake to avoid",
                "Slide 7: CTA and next move",
            ]
        }
        return hook, body, cta, structure

    def generate_thread_script(
        self,
        profile: CreatorProfileOut,
        idea: IdeaOut,
        request: ScriptGenerateRequest,
    ) -> tuple[str, str, str, dict[str, list[str]]]:
        mode = self._style_modifiers(request)
        hook = f"{idea.hook_angle} Thread: how creators can execute this this week. ({mode})"
        body = "Thread sequence with contrarian opener, framework posts, and authority CTA."
        cta = f"Reply 'THREAD' and I will share the implementation checklist for {profile.content_pillars[0]}."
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
        for idea in ideas:
            if idea.id == idea_id:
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

        selected = request.selected_format.strip().lower()
        if selected == "short-form":
            hook, body, cta, structure = self.generate_short_form_script(profile=profile, idea=idea, request=request)
        elif selected == "long-form":
            hook, body, cta, structure = self.generate_long_form_script(profile=profile, idea=idea, request=request)
        elif selected == "carousel":
            hook, body, cta, structure = self.generate_carousel_script(profile=profile, idea=idea, request=request)
        elif selected == "thread":
            hook, body, cta, structure = self.generate_thread_script(profile=profile, idea=idea, request=request)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported format. Use short-form, long-form, carousel, or thread.",
            )

        mode = self._style_modifiers(request)
        creator_notes = self._build_creator_notes(profile=profile, idea=idea, mode=mode)
        voice_match, tone_match, hook_match, strategic_alignment = self._build_scores(
            profile=profile,
            request=request,
        )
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
        )
        return await self.generated_scripts_repo.create(user_id=user_id, script=generated)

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

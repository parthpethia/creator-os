from collections.abc import Sequence
from uuid import UUID

from fastapi import HTTPException, status

from app.schemas.dna import CreatorProfileOut
from app.repos.creator_profiles_repo import CreatorProfilesRepository
from app.repos.ideas_repo import IdeasRepository
from app.schemas.ideas import IdeaOut
from app.services.ai_service import AIService


class IdeasService:
    def __init__(
        self,
        creator_profiles_repo: CreatorProfilesRepository,
        ideas_repo: IdeasRepository,
        ai_service: AIService,
    ) -> None:
        self.creator_profiles_repo = creator_profiles_repo
        self.ideas_repo = ideas_repo
        self.ai_service = ai_service

    def _format_preferences(self, content_style: str | None) -> list[str]:
        if content_style == "short-form":
            return ["short-form", "carousel", "thread", "short-form"]
        if content_style == "long-form":
            return ["long-form", "thread", "long-form", "carousel"]
        return ["short-form", "long-form", "carousel", "thread"]

    def _profile_fragments(self, profile: CreatorProfileOut) -> dict[str, str]:
        top_strength = profile.strategic_strengths[0] if profile.strategic_strengths else "clear strategic teaching"
        top_gap = profile.opportunity_gaps[0] if profile.opportunity_gaps else "emotional resonance"
        top_pillar = profile.content_pillars[0] if profile.content_pillars else "creator strategy"
        return {
            "tone": profile.tone.split(",")[0].strip(),
            "hook": profile.hook_style,
            "pacing": profile.pacing,
            "cta": profile.cta_style,
            "pillar": top_pillar,
            "strength": top_strength,
            "gap": top_gap,
        }

    def _build_idea(
        self,
        user_id: UUID,
        title: str,
        hook_angle: str,
        why_fits_dna: str,
        creator_alignment_rationale: str,
        recommended_format: str,
        category: str,
        strategic_goal: str,
        strategic_value_score: int,
    ) -> IdeaOut:
        return IdeaOut(
            user_id=user_id,
            topic_title=title,
            hook_angle=hook_angle,
            why_fits_dna=why_fits_dna,
            creator_alignment_rationale=creator_alignment_rationale,
            recommended_format=recommended_format,
            category=category,
            strategic_goal=strategic_goal,
            strategic_value_score=max(1, min(100, strategic_value_score)),
        )

    def generate_growth_ideas(
        self,
        user_id: UUID,
        profile: CreatorProfileOut,
        platform: str | None,
        niche: str | None,
        content_style: str | None,
    ) -> list[IdeaOut]:
        fragments = self._profile_fragments(profile)
        formats = self._format_preferences(content_style)
        platform_label = platform or "your platform"
        niche_label = niche or fragments["pillar"]
        return [
            self._build_idea(
                user_id=user_id,
                title=f"The 7-day {niche_label} reset creators on {platform_label} can start today",
                hook_angle=f"Most creators on {platform_label} are one system away from consistent growth.",
                why_fits_dna=f"Fits your {fragments['tone'].lower()} tone and {fragments['hook'].lower()}.",
                creator_alignment_rationale=f"Uses your strength in {fragments['strength'].lower()} with high-curiosity framing.",
                recommended_format=formats[0],
                category="Viral",
                strategic_goal="Growth",
                strategic_value_score=94,
            ),
            self._build_idea(
                user_id=user_id,
                title=f"The invisible {niche_label} mistake that stalls audience growth",
                hook_angle="Creators optimize content output but ignore strategic compounding.",
                why_fits_dna=f"Built for your {fragments['pacing'].lower()} and practical delivery style.",
                creator_alignment_rationale="Turns your authority voice into high-share diagnostic content.",
                recommended_format=formats[2],
                category="Viral",
                strategic_goal="Growth",
                strategic_value_score=91,
            ),
            self._build_idea(
                user_id=user_id,
                title=f"Growth decision tree: what to post next in {niche_label}",
                hook_angle="When creators feel stuck, they need decision systems, not motivation.",
                why_fits_dna=f"Matches your framework-first DNA and {fragments['cta'].lower()}.",
                creator_alignment_rationale="Converts your strategic clarity into repeatable audience growth loops.",
                recommended_format=formats[3],
                category="Evergreen",
                strategic_goal="Growth",
                strategic_value_score=89,
            ),
            self._build_idea(
                user_id=user_id,
                title=f"From idea chaos to growth machine: the {platform_label} weekly sprint",
                hook_angle="A simple sprint cadence beats random posting every time.",
                why_fits_dna=f"Supports your {fragments['tone'].lower()} style with tactical precision.",
                creator_alignment_rationale=f"Leverages your core pillar ({fragments['pillar']}) for compounding visibility.",
                recommended_format=formats[1],
                category="Community",
                strategic_goal="Growth",
                strategic_value_score=87,
            ),
        ]

    def generate_authority_ideas(
        self,
        user_id: UUID,
        profile: CreatorProfileOut,
        platform: str | None,
        niche: str | None,
        content_style: str | None,
    ) -> list[IdeaOut]:
        fragments = self._profile_fragments(profile)
        formats = self._format_preferences(content_style)
        platform_label = platform or "your channel"
        niche_label = niche or fragments["pillar"]
        return [
            self._build_idea(
                user_id=user_id,
                title=f"The strategic playbook top {niche_label} creators on {platform_label} actually use",
                hook_angle="Authority is earned through strategic clarity, not louder opinions.",
                why_fits_dna=f"Amplifies your {fragments['tone'].lower()} authority and {fragments['hook'].lower()}.",
                creator_alignment_rationale="Positions you as the category thinker with practical systems.",
                recommended_format=formats[1],
                category="Authority",
                strategic_goal="Authority",
                strategic_value_score=95,
            ),
            self._build_idea(
                user_id=user_id,
                title=f"Why most advice in {niche_label} fails under real creator constraints",
                hook_angle="Generic best practices break when context is ignored.",
                why_fits_dna=f"Built around your analytical lens and {fragments['pacing'].lower()}.",
                creator_alignment_rationale="Elevates your brand through differentiated strategic reasoning.",
                recommended_format=formats[3],
                category="Authority",
                strategic_goal="Authority",
                strategic_value_score=92,
            ),
            self._build_idea(
                user_id=user_id,
                title=f"Creator scorecard: the 5 metrics that predict authority growth",
                hook_angle="Most creators track activity. Few track strategic influence.",
                why_fits_dna=f"Aligns with your pillar on {fragments['pillar'].lower()} and educational precision.",
                creator_alignment_rationale="Converts your strengths into a reusable decision framework.",
                recommended_format=formats[2],
                category="Evergreen",
                strategic_goal="Authority",
                strategic_value_score=90,
            ),
            self._build_idea(
                user_id=user_id,
                title="Authority without arrogance: the communication framework",
                hook_angle="High trust comes from structured confidence, not certainty theater.",
                why_fits_dna=f"Combines your {fragments['tone'].lower()} tone with tactical CTA flow.",
                creator_alignment_rationale="Deepens credibility while preserving audience trust.",
                recommended_format=formats[0],
                category="Community",
                strategic_goal="Authority",
                strategic_value_score=86,
            ),
        ]

    def generate_engagement_ideas(
        self,
        user_id: UUID,
        profile: CreatorProfileOut,
        platform: str | None,
        niche: str | None,
        content_style: str | None,
    ) -> list[IdeaOut]:
        fragments = self._profile_fragments(profile)
        formats = self._format_preferences(content_style)
        platform_label = platform or "your audience"
        niche_label = niche or fragments["pillar"]
        return [
            self._build_idea(
                user_id=user_id,
                title=f"3 audience questions in {niche_label} that should shape your next month",
                hook_angle=f"If {platform_label} asked better questions, your content strategy would change today.",
                why_fits_dna=f"Uses your {fragments['hook'].lower()} and strategic teaching structure.",
                creator_alignment_rationale="Drives comments and saves while reinforcing your core authority.",
                recommended_format=formats[2],
                category="Community",
                strategic_goal="Engagement",
                strategic_value_score=93,
            ),
            self._build_idea(
                user_id=user_id,
                title=f"The retention rewrite: where your {niche_label} scripts lose attention",
                hook_angle="Most drop-off happens at predictable moments creators can fix.",
                why_fits_dna=f"Directly targets your gap: {fragments['gap'].lower()}.",
                creator_alignment_rationale="Creates high discussion density from self-audit style content.",
                recommended_format=formats[1],
                category="Evergreen",
                strategic_goal="Engagement",
                strategic_value_score=90,
            ),
            self._build_idea(
                user_id=user_id,
                title="Before/after script teardown: from low watch-time to high retention",
                hook_angle="One structural change can transform viewer behavior.",
                why_fits_dna=f"Fits your practical style and {fragments['cta'].lower()}.",
                creator_alignment_rationale="Pairs authority with audience participation in comments.",
                recommended_format=formats[0],
                category="Viral",
                strategic_goal="Engagement",
                strategic_value_score=88,
            ),
            self._build_idea(
                user_id=user_id,
                title=f"Live content audit format for {platform_label}",
                hook_angle="Turn your audience's weak drafts into strategic wins in real time.",
                why_fits_dna=f"Extends your strengths in {fragments['strength'].lower()}.",
                creator_alignment_rationale="Builds trust and two-way engagement through direct utility.",
                recommended_format=formats[3],
                category="Community",
                strategic_goal="Engagement",
                strategic_value_score=85,
            ),
        ]

    def rank_ideas(self, ideas: Sequence[IdeaOut], preferred_goal: str | None) -> list[IdeaOut]:
        normalized_goal = (preferred_goal or "").strip().lower()
        def score(idea: IdeaOut) -> int:
            bonus = 3 if normalized_goal and idea.strategic_goal.lower() == normalized_goal else 0
            authority_bonus = 2 if idea.category.lower() == "authority" else 0
            return idea.strategic_value_score + bonus + authority_bonus
        return sorted(ideas, key=score, reverse=True)

    async def generate(
        self,
        user_id: UUID,
        count: int,
        goal: str | None,
        platform: str | None = None,
        niche: str | None = None,
        content_style: str | None = None,
    ) -> tuple[list[IdeaOut], IdeaOut | None]:
        profile = await self.creator_profiles_repo.get_by_user(user_id=user_id)
        if not profile:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Creator profile not found. Run DNA analysis first.",
            )

        growth = self.generate_growth_ideas(
            user_id=user_id,
            profile=profile,
            platform=platform,
            niche=niche,
            content_style=content_style,
        )
        authority = self.generate_authority_ideas(
            user_id=user_id,
            profile=profile,
            platform=platform,
            niche=niche,
            content_style=content_style,
        )
        engagement = self.generate_engagement_ideas(
            user_id=user_id,
            profile=profile,
            platform=platform,
            niche=niche,
            content_style=content_style,
        )

        ranked = self.rank_ideas([*growth, *authority, *engagement], preferred_goal=goal)
        capped_count = max(1, min(count, 20))
        selected = ranked[:capped_count]
        persisted = await self.ideas_repo.replace_for_user(user_id=user_id, ideas=selected)
        best_next_move = persisted[0] if persisted else None
        return persisted, best_next_move

    async def get_latest(self, user_id: UUID, limit: int = 12) -> tuple[list[IdeaOut], IdeaOut | None]:
        capped_limit = max(1, min(limit, 20))
        ideas = await self.ideas_repo.list_latest_by_user(user_id=user_id, limit=capped_limit)
        best_next_move = ideas[0] if ideas else None
        return ideas, best_next_move

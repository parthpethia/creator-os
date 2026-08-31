from collections.abc import Sequence
from uuid import UUID

from app.repos.supabase_client import RepositoryError, SupabaseRepoClient
from app.schemas.ideas import IdeaOut


class IdeasRepository:
    _ALIGNMENT_SPLIT = "\n\n[alignment]\n"
    _in_memory_store: dict[str, list[IdeaOut]] = {}

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    def _to_row(self, user_id: UUID, idea: IdeaOut) -> dict:
        why_fits_dna = idea.why_fits_dna
        if idea.creator_alignment_rationale:
            why_fits_dna = f"{why_fits_dna}{self._ALIGNMENT_SPLIT}{idea.creator_alignment_rationale}"
        return {
            "id": str(idea.id),
            "user_id": str(user_id),
            "topic_title": idea.topic_title,
            "hook_angle": idea.hook_angle,
            "why_fits_dna": why_fits_dna,
            "recommended_format": idea.recommended_format,
            "category": idea.category,
            "strategic_goal": idea.strategic_goal,
            "strategic_value_score": idea.strategic_value_score,
            "is_saved": False,
            "source_profile_version": 1,
        }

    def _to_schema(self, row: dict) -> IdeaOut:
        why_fits_dna = row.get("why_fits_dna") or ""
        creator_alignment_rationale = ""
        if self._ALIGNMENT_SPLIT in why_fits_dna:
            why_fits_dna, creator_alignment_rationale = why_fits_dna.split(self._ALIGNMENT_SPLIT, maxsplit=1)
        return IdeaOut(
            id=row["id"],
            user_id=row["user_id"],
            topic_title=row["topic_title"],
            hook_angle=row["hook_angle"],
            why_fits_dna=why_fits_dna,
            creator_alignment_rationale=creator_alignment_rationale,
            recommended_format=row["recommended_format"],
            category=row["category"],
            strategic_goal=row["strategic_goal"],
            strategic_value_score=row["strategic_value_score"],
            created_at=row.get("created_at") or "",
            updated_at=row.get("updated_at") or "",
        )

    async def replace_for_user(self, user_id: UUID, ideas: Sequence[IdeaOut]) -> list[IdeaOut]:
        u_key = str(user_id)
        self._in_memory_store[u_key] = list(ideas)

        self.db.ensure_user_row(user_id=user_id)
        try:
            self.db.client.table("generated_ideas").delete().eq("user_id", u_key).execute()
        except Exception:
            pass

        if not ideas:
            return []
        payload = [self._to_row(user_id=user_id, idea=idea) for idea in ideas]
        try:
            response = self.db.client.table("generated_ideas").insert(payload).execute()
            rows = self.db.ensure_data(response, "Failed to replace generated ideas")
            return [self._to_schema(row) for row in rows]
        except Exception:
            return list(ideas)

    async def list_by_user(self, user_id: UUID) -> list[IdeaOut]:
        u_key = str(user_id)
        if u_key in self._in_memory_store and self._in_memory_store[u_key]:
            return self._in_memory_store[u_key]

        try:
            response = (
                self.db.client.table("generated_ideas")
                .select("*")
                .eq("user_id", str(user_id))
                .order("created_at", desc=True)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to list generated ideas")
            return [self._to_schema(row) for row in rows]
        except Exception:
            return self._in_memory_store.get(u_key, [])

    async def list_latest_by_user(self, user_id: UUID, limit: int = 10) -> list[IdeaOut]:
        return await self.list_by_user(user_id=user_id)


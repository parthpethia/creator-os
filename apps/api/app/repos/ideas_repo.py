from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from app.repos.supabase_client import RepositoryError, SupabaseRepoClient
from app.schemas.ideas import IdeaOut, IdeaScoreBreakdown


class IdeasRepository:
    _ALIGNMENT_SPLIT = "\n\n[alignment]\n"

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
            "is_saved": getattr(idea, "is_saved", False),
            "source_profile_version": 1,
            "outcome_status": getattr(idea, "outcome_status", "GENERATED"),
            "supporting_evidence": getattr(idea, "supporting_evidence", []),
            "creator_fit_score": getattr(idea, "creator_fit_score", None),
            "evidence_strength": getattr(idea, "evidence_strength", None),
        }

    def _to_schema(self, row: dict) -> IdeaOut:
        why_fits_dna = row.get("why_fits_dna") or ""
        creator_alignment_rationale = ""
        if self._ALIGNMENT_SPLIT in why_fits_dna:
            why_fits_dna, creator_alignment_rationale = why_fits_dna.split(self._ALIGNMENT_SPLIT, maxsplit=1)

        base_score = int(row.get("strategic_value_score") or 85)
        fit_score = int(row.get("creator_fit_score") or min(99, base_score + 2))
        scores = IdeaScoreBreakdown(
            creator_fit=fit_score,
            audience_fit=min(99, base_score - 1),
            trend_momentum=min(99, base_score - 4 if row.get("category") == "Evergreen" else base_score + 3),
            originality=min(99, base_score + 1),
            execution_difficulty=max(20, 100 - base_score + 15),
            overall_opportunity=base_score,
        )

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
            is_saved=bool(row.get("is_saved", False)),
            scores=scores,
            why_this_creator=row.get("why_this_creator") or why_fits_dna or None,
            why_now=row.get("why_now"),
            supporting_evidence=row.get("supporting_evidence") or [],
            creator_fit_score=fit_score,
            evidence_strength=float(row.get("evidence_strength") or 1.0),
            outcome_status=row.get("outcome_status") or "GENERATED",
            created_at=row.get("created_at") or "",
            updated_at=row.get("updated_at") or "",
        )

    async def replace_for_user(self, user_id: UUID, ideas: Sequence[IdeaOut]) -> list[IdeaOut]:
        u_key = str(user_id)
        self.db.ensure_user_row(user_id=user_id)
        try:
            self.db.client.table("generated_ideas").delete().eq("user_id", u_key).eq("is_saved", False).execute()
            if not ideas:
                return await self.list_by_user(user_id=user_id)
            payload = [self._to_row(user_id=user_id, idea=idea) for idea in ideas]
            response = self.db.client.table("generated_ideas").insert(payload).execute()
            rows = self.db.ensure_data(response, "Failed to replace generated ideas")
            return [self._to_schema(row) for row in rows]
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to replace generated ideas: {exc}") from exc

    async def get_by_id(self, user_id: UUID, idea_id: UUID) -> IdeaOut | None:
        try:
            response = (
                self.db.client.table("generated_ideas")
                .select("*")
                .eq("user_id", str(user_id))
                .eq("id", str(idea_id))
                .limit(1)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to get idea")
            return self._to_schema(rows[0]) if rows else None
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to get idea: {exc}") from exc

    async def set_saved(self, user_id: UUID, idea_id: UUID, is_saved: bool = True) -> IdeaOut | None:
        try:
            response = (
                self.db.client.table("generated_ideas")
                .update({"is_saved": is_saved})
                .eq("user_id", str(user_id))
                .eq("id", str(idea_id))
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to update saved state")
            return self._to_schema(rows[0]) if rows else None
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to update saved state: {exc}") from exc

    async def insert_idea(self, user_id: UUID, idea: IdeaOut) -> IdeaOut:
        self.db.ensure_user_row(user_id=user_id)
        payload = self._to_row(user_id=user_id, idea=idea)
        try:
            response = self.db.client.table("generated_ideas").insert([payload]).execute()
            rows = self.db.ensure_data(response, "Failed to insert idea")
            return self._to_schema(rows[0])
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to insert idea: {exc}") from exc

    async def list_by_user(self, user_id: UUID, limit: int = 100) -> list[IdeaOut]:
        try:
            response = (
                self.db.client.table("generated_ideas")
                .select("*")
                .eq("user_id", str(user_id))
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to list generated ideas")
            return [self._to_schema(row) for row in rows]
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to list generated ideas: {exc}") from exc

    async def list_latest_by_user(self, user_id: UUID, limit: int = 20) -> list[IdeaOut]:
        return await self.list_by_user(user_id=user_id, limit=limit)

"""Content Attribution & Outcome Tracking Service.

Maintains the closed-loop chain:
generated_idea -> generated_script -> publication -> social_content -> performance_snapshots -> outcome
Supports explicit publishing attribution, manual external publish linking, and outcome state updates.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.repos.content_performance_repo import ContentPerformanceRepository
from app.repos.generated_scripts_repo import GeneratedScriptsRepository
from app.repos.ideas_repo import IdeasRepository
from app.repos.social_content_repo import SocialContentRepository
from app.repos.supabase_client import SupabaseRepoClient

logger = logging.getLogger(__name__)


class AttributionService:
    """Service managing script-to-content attribution and idea outcomes."""

    def __init__(
        self,
        scripts_repo: GeneratedScriptsRepository | None = None,
        content_repo: SocialContentRepository | None = None,
        performance_repo: ContentPerformanceRepository | None = None,
        ideas_repo: IdeasRepository | None = None,
    ) -> None:
        self.scripts_repo = scripts_repo or GeneratedScriptsRepository()
        self.content_repo = content_repo or SocialContentRepository()
        self.performance_repo = performance_repo or ContentPerformanceRepository()
        self.ideas_repo = ideas_repo or IdeasRepository()
        self.db = SupabaseRepoClient.from_settings()

    async def link_script_to_social_content(
        self,
        user_id: UUID,
        script_id: UUID | str,
        social_content_id: UUID | str,
        attribution_method: str = "CREATOR_CONFIRMED",
    ) -> dict[str, Any]:
        """Explicitly attribute social content to a generated script."""
        u_key = str(user_id)
        s_id = str(script_id)
        c_id = str(social_content_id)
        now_str = datetime.now(timezone.utc).isoformat()

        # Update in-memory stores if running in test/mock mode
        if hasattr(self.scripts_repo, "_in_memory_store"):
            for val in self.scripts_repo._in_memory_store.values():
                items = val if isinstance(val, list) else [val]
                for s in items:
                    s_id_match = str(s.get("id")) if isinstance(s, dict) else str(getattr(s, "id", ""))
                    if s_id_match == s_id:
                        if isinstance(s, dict):
                            s["social_content_id"] = c_id
                            s["publication_status"] = "PUBLISHED"
                            s["published_at"] = now_str
                        else:
                            setattr(s, "social_content_id", c_id)
                            setattr(s, "publication_status", "PUBLISHED")
                            setattr(s, "published_at", now_str)

        if hasattr(self.content_repo, "_in_memory_store"):
            for c in self.content_repo._in_memory_store.values():
                if str(c.get("id")) == c_id:
                    c["generated_script_id"] = s_id
                    c["attribution_method"] = attribution_method

        # Update database tables
        try:
            self.db.client.table("generated_scripts").update({
                "social_content_id": c_id,
                "publication_status": "PUBLISHED",
                "published_at": now_str,
            }).eq("id", s_id).execute()
        except Exception as exc:
            logger.debug("Database update generated_scripts attribution: %s", exc)

        try:
            self.db.client.table("social_content").update({
                "generated_script_id": s_id,
                "attribution_method": attribution_method,
            }).eq("id", c_id).execute()
        except Exception as exc:
            logger.debug("Database update social_content attribution: %s", exc)

        return {
            "script_id": s_id,
            "social_content_id": c_id,
            "attribution_method": attribution_method,
            "linked_at": now_str,
        }

    async def record_external_publish(
        self,
        user_id: UUID,
        script_id: UUID | str,
        platform: str,
        external_url: str,
        platform_content_id: str | None = None,
    ) -> dict[str, Any]:
        """Record manual external publishing by the creator and attempt auto-linkage."""
        u_key = str(user_id)
        s_id = str(script_id)
        now_str = datetime.now(timezone.utc).isoformat()

        # Update script record
        if hasattr(self.scripts_repo, "_in_memory_store") and u_key in self.scripts_repo._in_memory_store:
            for s in self.scripts_repo._in_memory_store[u_key]:
                if str(s.get("id")) == s_id:
                    s["publication_status"] = "EXTERNAL_PUBLISH"
                    s["external_url"] = external_url
                    s["platform_post_id"] = platform_content_id
                    s["published_at"] = now_str

        try:
            self.db.client.table("generated_scripts").update({
                "publication_status": "EXTERNAL_PUBLISH",
                "external_url": external_url,
                "platform_post_id": platform_content_id,
                "published_at": now_str,
            }).eq("id", s_id).execute()
        except Exception as exc:
            logger.debug("Database update external publish: %s", exc)

        # Check if matching social content exists
        matched_content = None
        all_content = await self.content_repo.list_by_user(user_id, limit=100)
        for c in all_content:
            if platform_content_id and str(c.get("platform_content_id")) == str(platform_content_id):
                matched_content = c
                break
            if external_url and c.get("url") and c.get("url").strip() == external_url.strip():
                matched_content = c
                break

        if matched_content:
            await self.link_script_to_social_content(
                user_id=user_id,
                script_id=s_id,
                social_content_id=matched_content["id"],
                attribution_method="DETERMINISTIC_MATCH",
            )

        return {
            "script_id": s_id,
            "status": "EXTERNAL_PUBLISH",
            "external_url": external_url,
            "matched_content_id": matched_content.get("id") if matched_content else None,
        }

    async def evaluate_idea_outcomes(self, user_id: UUID) -> list[dict[str, Any]]:
        """Evaluate outcomes for ideas that resulted in published and measured content."""
        baseline = await self.performance_repo.get_creator_baseline(user_id)
        if not baseline or baseline.get("sample_size", 0) == 0:
            return []

        median_views = baseline.get("median_views", 0.0)
        median_retention = baseline.get("median_retention", 0.0)

        scripts = await self.scripts_repo.list_by_user(user_id, limit=100)
        results = []

        for script in scripts:
            c_id = script.get("social_content_id") if isinstance(script, dict) else getattr(script, "social_content_id", None)
            idea_id = script.get("idea_id") if isinstance(script, dict) else getattr(script, "idea_id", None)
            script_id = script.get("id") if isinstance(script, dict) else getattr(script, "id", None)
            if not c_id or not idea_id:
                continue

            snapshots = await self.performance_repo.get_snapshots_for_content(c_id, limit=5)
            if not snapshots:
                continue

            latest_snap = snapshots[0]
            views = latest_snap.get("views")
            retention = latest_snap.get("avg_view_percentage")

            if views is None:
                continue

            # Determine outcome relative to baseline
            outcome_status = "MEASURED"
            if median_views > 0:
                view_ratio = views / median_views
                ret_diff = (retention - median_retention) if (retention is not None and median_retention > 0) else 0.0

                if view_ratio >= 1.25 or ret_diff >= 5.0:
                    outcome_status = "SUCCESS"
                elif view_ratio <= 0.75 or ret_diff <= -5.0:
                    outcome_status = "UNDERPERFORMED"
                else:
                    outcome_status = "MEASURED"

            # Update idea outcome
            if hasattr(self.ideas_repo, "_in_memory_store") and str(user_id) in self.ideas_repo._in_memory_store:
                for it in self.ideas_repo._in_memory_store[str(user_id)]:
                    it_id = str(it.get("id")) if isinstance(it, dict) else str(getattr(it, "id", ""))
                    if it_id == str(idea_id):
                        if isinstance(it, dict):
                            it["outcome_status"] = outcome_status
                        else:
                            setattr(it, "outcome_status", outcome_status)

            try:
                self.db.client.table("generated_ideas").update({
                    "outcome_status": outcome_status,
                }).eq("id", str(idea_id)).execute()
            except Exception:
                pass

            results.append({
                "idea_id": str(idea_id),
                "script_id": str(script.get("id")),
                "social_content_id": str(c_id),
                "outcome_status": outcome_status,
                "views": views,
                "baseline_views": median_views,
            })

        return results

    async def get_attribution_chain(self, user_id: UUID, idea_id: UUID | str) -> dict[str, Any]:
        """Fetch the full lineage chain for an idea: Idea -> Script -> Content -> Performance."""
        u_key = str(user_id)
        i_id = str(idea_id)

        # 1. Fetch idea
        idea = None
        if hasattr(self.ideas_repo, "_in_memory_store") and u_key in self.ideas_repo._in_memory_store:
            for it in self.ideas_repo._in_memory_store[u_key]:
                it_id = str(it.get("id")) if isinstance(it, dict) else str(getattr(it, "id", ""))
                if it_id == i_id:
                    idea = it
                    break

        if not idea:
            try:
                res = self.db.client.table("generated_ideas").select("*").eq("id", i_id).limit(1).execute()
                if res.data:
                    idea = res.data[0]
            except Exception:
                pass

        # 2. Fetch script
        matched_script = None
        scripts = await self.scripts_repo.list_by_user(user_id, limit=100)
        for s in scripts:
            s_idea_id = str(s.get("idea_id")) if isinstance(s, dict) else str(getattr(s, "idea_id", ""))
            if s_idea_id == i_id:
                matched_script = s
                break

        # 3. Fetch content
        content = None
        snapshots = []
        s_cid = matched_script.get("social_content_id") if isinstance(matched_script, dict) else getattr(matched_script, "social_content_id", None) if matched_script else None
        if matched_script and s_cid:
            c_id = s_cid
            all_content = await self.content_repo.list_by_user(user_id, limit=100)
            for c in all_content:
                if str(c.get("id")) == str(c_id):
                    content = c
                    break
            snapshots = await self.performance_repo.get_snapshots_for_content(c_id, limit=10)

        idea_status = "NOT_FOUND"
        if idea:
            idea_status = idea.get("outcome_status", "GENERATED") if isinstance(idea, dict) else getattr(idea, "outcome_status", "GENERATED")

        return {
            "idea": idea,
            "script": matched_script,
            "social_content": content,
            "performance_snapshots": snapshots,
            "outcome_status": idea_status,
        }

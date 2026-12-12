from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.repos.supabase_client import RepositoryError, SupabaseRepoClient
from app.schemas.workspace import WorkspaceStateOut, WorkspaceStateUpdateIn

logger = logging.getLogger(__name__)


class WorkspaceRepository:
    """Authoritative repository for ``workspace_state``."""

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    async def get_by_user_id(self, user_id: UUID) -> WorkspaceStateOut:
        u_key = str(user_id)
        try:
            self.db.ensure_user_row(user_id=user_id)
            res = (
                self.db.client.table("workspace_state")
                .select("*")
                .eq("user_id", u_key)
                .limit(1)
                .execute()
            )
            rows = self.db.ensure_data(res, "Failed to fetch workspace state")
            if rows:
                return self._to_schema(rows[0])

            default_row = {
                "user_id": u_key,
                "onboarding_status": "not_started",
                "profile_complete": False,
                "platform_connected": False,
                "corpus_ready": False,
                "dna_status": "pending",
                "dna_version": 0,
                "first_ideas_generated": False,
                "first_script_created": False,
                "preferred_content_style": "mixed",
            }
            insert_res = self.db.client.table("workspace_state").insert(default_row).execute()
            inserted = self.db.ensure_data(insert_res, "Failed to initialize workspace state")
            return self._to_schema(inserted[0])
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to load workspace state: {exc}") from exc

    async def update_state(self, user_id: UUID, updates: WorkspaceStateUpdateIn) -> WorkspaceStateOut:
        current = await self.get_by_user_id(user_id)
        u_key = str(user_id)

        update_dict = updates.model_dump(exclude_unset=True)
        if not update_dict:
            return current

        update_payload: dict[str, Any] = {}
        for k, v in update_dict.items():
            if isinstance(v, datetime):
                update_payload[k] = v.isoformat()
            else:
                update_payload[k] = v
        update_payload["updated_at"] = datetime.now(timezone.utc).isoformat()

        try:
            self.db.ensure_user_row(user_id=user_id)
            res = (
                self.db.client.table("workspace_state")
                .upsert({"user_id": u_key, **update_payload}, on_conflict="user_id")
                .execute()
            )
            rows = self.db.ensure_data(res, "Failed to update workspace state")
            return self._to_schema(rows[0])
        except RepositoryError:
            raise
        except Exception as exc:
            raise RepositoryError(f"Failed to update workspace state: {exc}") from exc

    @staticmethod
    def _to_schema(row: dict[str, Any]) -> WorkspaceStateOut:
        return WorkspaceStateOut(
            user_id=UUID(str(row["user_id"])),
            onboarding_status=row.get("onboarding_status", "not_started"),
            profile_complete=bool(row.get("profile_complete", False)),
            platform_connected=bool(row.get("platform_connected", False)),
            corpus_ready=bool(row.get("corpus_ready", False)),
            dna_status=row.get("dna_status", "pending"),
            dna_version=int(row.get("dna_version", 0)),
            first_ideas_generated=bool(row.get("first_ideas_generated", False)),
            first_script_created=bool(row.get("first_script_created", False)),
            last_processed_at=row.get("last_processed_at"),
            last_error=row.get("last_error"),
            preferred_content_style=row.get("preferred_content_style") or "mixed",
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )

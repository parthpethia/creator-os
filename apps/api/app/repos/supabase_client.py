import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Any
from uuid import UUID

from supabase import Client, create_client

from app.core.config import get_settings

logger = logging.getLogger(__name__)



class RepositoryError(RuntimeError):
    """Raised when repository persistence operations fail."""


@dataclass
class SupabaseRepoClient:
    client: Client

    @classmethod
    def from_settings(cls) -> "SupabaseRepoClient":
        settings = get_settings()
        if not settings.supabase_url or not settings.supabase_service_role_key:
            raise RepositoryError(
                "Supabase persistence is not configured. Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY. "
                "For local dev, copy apps/api/.env.example to apps/api/.env and fill in your Supabase project values."
            )
        return cls(
            client=create_client(
                settings.supabase_url,
                settings.supabase_service_role_key,
            )
        )

    def ensure_user_row(self, user_id: UUID) -> None:
        # Keeps FK chain valid: auth.users -> public.users -> product tables.
        # Uses INSERT with ON CONFLICT DO NOTHING to avoid overwriting
        # real user data (email, display_name) with placeholders.
        placeholder_email = f"{user_id}@creatoros.local"
        payload = {
            "id": str(user_id),
            "email": placeholder_email,
            "display_name": "Creator",
        }
        try:
            response = (
                self.client.table("users")
                .upsert(payload, on_conflict="id", ignore_duplicates=True)
                .execute()
            )
            if getattr(response, "error", None):
                logger.debug(f"ensure_user_row non-fatal error: {response.error}")
        except Exception as exc:
            logger.debug(f"ensure_user_row exception ignored: {exc}")


    @staticmethod
    def ensure_data(response: Any, failure_message: str) -> list[dict[str, Any]]:
        if getattr(response, "error", None):
            raise RepositoryError(f"{failure_message}: {response.error}")
        data = getattr(response, "data", None)
        if not isinstance(data, list):
            raise RepositoryError(f"{failure_message}: malformed database response")
        return data


# Backward-compatible alias used by comparisons_repo.py
SupabaseClient = SupabaseRepoClient


@lru_cache
def get_supabase_client() -> SupabaseRepoClient:
    """Return a singleton SupabaseRepoClient instance.

    Used by factory.py and any repo that needs the shared Supabase client
    without constructing its own.
    """
    return SupabaseRepoClient.from_settings()

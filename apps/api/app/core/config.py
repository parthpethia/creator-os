from functools import lru_cache
from os import getenv
from pathlib import Path


def _load_dotenv_if_present() -> None:
    """Load environment variables from apps/api/.env if it exists.

    This keeps local development ergonomic without impacting production,
    where env vars should be injected by the runtime.
    """

    try:
        from dotenv import load_dotenv  # type: ignore
    except Exception:
        return

    dotenv_path = Path(__file__).resolve().parents[2] / ".env"
    if dotenv_path.exists():
        load_dotenv(dotenv_path=dotenv_path, override=False)


_load_dotenv_if_present()


class Settings:
    def __init__(self) -> None:
        self.app_name = getenv("APP_NAME", "CreatorOS API")
        self.environment = getenv("ENVIRONMENT", "development")
        self.api_v1_prefix = getenv("API_V1_PREFIX", "/api/v1")
        self.app_host = getenv("APP_HOST", "0.0.0.0")
        self.app_port = int(getenv("PORT", getenv("APP_PORT", "8000")))
        self.app_reload = getenv("APP_RELOAD", "false").lower() == "true"
        self.log_level = getenv("LOG_LEVEL", "info")

        self.cors_allowed_origins = [
            origin.strip()
            for origin in getenv("CORS_ALLOWED_ORIGINS", "http://localhost:3000").split(",")
            if origin.strip()
        ]

        # Supabase-ready configuration (optional in MVP local mode).
        self.supabase_url = getenv("SUPABASE_URL", "")
        self.supabase_service_role_key = getenv("SUPABASE_SERVICE_ROLE_KEY", "")
        self.supabase_bucket_scripts = getenv("SUPABASE_BUCKET_SCRIPTS", "scripts")
        self.supabase_jwt_secret = getenv("SUPABASE_JWT_SECRET", "")

        # Future-ready AI provider selection.
        self.ai_provider = getenv("AI_PROVIDER", "mock")
        self.openai_api_key = getenv("OPENAI_API_KEY", "")
        self.anthropic_api_key = getenv("ANTHROPIC_API_KEY", "")
        self.hf_api_key = getenv("HF_API_KEY", "")

        # --- Voice retrieval (Sprint 4) ---
        self.voice_similarity_threshold = float(
            getenv("VOICE_SIMILARITY_THRESHOLD", "0.05")
        )  # 0.05 for mock embeddings; raise to ~0.65 for real

        self.voice_retrieval_per_category = int(
            getenv("VOICE_RETRIEVAL_PER_CATEGORY", "3")
        )  # Top-k chunks per category before dedup

        self.voice_retrieval_categories = ["hook", "body", "cta", "vocabulary"]

        # Quality floor — below this avg similarity, voice influence
        # is reduced or disabled entirely to prevent noisy guidance.
        self.voice_quality_floor = float(
            getenv("VOICE_QUALITY_FLOOR", "0.03")
        )  # 0.03 for mock; raise to ~0.55 for real embeddings

        # Vocabulary bias cap.
        self.voice_max_vocabulary_hints = int(
            getenv("VOICE_MAX_VOCABULARY_HINTS", "5")
        )

        # A/B mode — env-level default (can be overridden per-request).
        self.use_voice_context = getenv(
            "USE_VOICE_CONTEXT", "true"
        ).lower() == "true"

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    def validate_for_runtime(self) -> None:
        if self.is_production:
            required = {
                "SUPABASE_URL": self.supabase_url,
                "SUPABASE_SERVICE_ROLE_KEY": self.supabase_service_role_key,
                "SUPABASE_JWT_SECRET": self.supabase_jwt_secret,
            }
            missing = [name for name, value in required.items() if not value]
            if missing:
                raise RuntimeError(f"Missing required production env vars: {', '.join(missing)}")

            if not self.cors_allowed_origins:
                raise RuntimeError("CORS_ALLOWED_ORIGINS must include at least one trusted origin in production.")

            if "*" in self.cors_allowed_origins:
                raise RuntimeError("Wildcard CORS origin is not allowed in production.")


@lru_cache
def get_settings() -> Settings:
    return Settings()

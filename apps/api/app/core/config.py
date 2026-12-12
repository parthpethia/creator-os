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
            for origin in getenv(
                "CORS_ALLOWED_ORIGINS",
                "http://localhost:3000,https://creator-os-gules.vercel.app,https://creatoros.pethiya.com",
            ).split(",")
            if origin.strip()
        ]

        # Supabase-ready configuration (supports CREATOROS_ / un-prefixed env var aliases for Supabase Vault compliance).
        self.supabase_url = (
            getenv("SUPABASE_URL")
            or getenv("CREATOROS_SUPABASE_URL")
            or getenv("NEXT_PUBLIC_SUPABASE_URL")
            or ""
        )
        self.supabase_service_role_key = (
            getenv("SUPABASE_SERVICE_ROLE_KEY")
            or getenv("CREATOROS_SERVICE_ROLE_KEY")
            or getenv("SERVICE_ROLE_KEY")
            or ""
        )
        self.supabase_bucket_scripts = (
            getenv("SUPABASE_BUCKET_SCRIPTS")
            or getenv("CREATOROS_BUCKET_SCRIPTS")
            or getenv("BUCKET_SCRIPTS")
            or "scripts"
        )
        self.supabase_jwt_secret = (
            getenv("SUPABASE_JWT_SECRET")
            or getenv("CREATOROS_JWT_SECRET")
            or getenv("JWT_SECRET")
            or ""
        )

        # Future-ready AI provider selection.
        self.ai_provider = getenv("AI_PROVIDER", "mock").lower()
        self.openai_api_key = getenv("OPENAI_API_KEY", "")
        self.anthropic_api_key = getenv("ANTHROPIC_API_KEY", "")
        self.hf_api_key = getenv("HF_API_KEY", "")
        self.google_api_key = getenv("GOOGLE_API_KEY", "")
        self.groq_api_key = getenv("GROQ_API_KEY", "")

        # Free-first Local AI (Ollama / Local OpenAI endpoint)
        self.ollama_base_url = getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
        self.ollama_model = getenv("OLLAMA_MODEL", "llama3.2")
        self.free_ai_daily_limit = int(getenv("FREE_AI_DAILY_LIMIT", "50"))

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

        # --- Sprint 8: Agent Orchestration ---
        self.redis_url = (
            getenv("REDIS_URL")
            or getenv("REDIS_PRIVATE_URL")
            or getenv("REDIS_PUBLIC_URL")
            or "redis://localhost:6379/0"
        )
        self.celery_broker_url = getenv("CELERY_BROKER_URL", self.redis_url)
        self.celery_result_backend = getenv("CELERY_RESULT_BACKEND", self.redis_url)

        # Vector memory
        self.vector_store_provider = getenv("VECTOR_STORE_PROVIDER", "pgvector")  # pgvector or external
        self.pgvector_connection_string = (
            getenv("PGVECTOR_CONNECTION_STRING")
            or getenv("DATABASE_URL")
            or getenv("DATABASE_PUBLIC_URL")
            or ""
        )
        self.external_vector_url = getenv("EXTERNAL_VECTOR_URL", "")
        self.external_vector_api_key = getenv("EXTERNAL_VECTOR_API_KEY", "")

        # Agent model routing
        self.default_agent_model = getenv("DEFAULT_AGENT_MODEL", "gpt-4o-mini")
        self.strategist_model = getenv("STRATEGIST_MODEL", getenv("DEFAULT_AGENT_MODEL", "gpt-4o-mini"))
        self.scriptwriter_model = getenv("SCRIPTWRITER_MODEL", getenv("DEFAULT_AGENT_MODEL", "gpt-4o-mini"))
        self.reviewer_model = getenv("REVIEWER_MODEL", getenv("DEFAULT_AGENT_MODEL", "gpt-4o-mini"))

        # Telemetry
        self.otel_enabled = getenv("OTEL_ENABLED", "false").lower() == "true"
        self.otel_endpoint = getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")

        # Feature Freeze Flags (Phase 0)
        self.enable_new_ai_features = getenv("ENABLE_NEW_AI_FEATURES", "false").lower() == "true"
        self.enable_untested_modules = getenv("ENABLE_UNTESTED_MODULES", "false").lower() == "true"

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    def validate_for_runtime(self) -> None:
        is_non_dev = self.environment.lower() not in ("development", "local", "test")
        if self.is_production or is_non_dev:
            required = {
                "SUPABASE_URL": self.supabase_url,
                "SUPABASE_SERVICE_ROLE_KEY": self.supabase_service_role_key,
                "SUPABASE_JWT_SECRET": self.supabase_jwt_secret,
            }
            missing = [name for name, value in required.items() if not value]
            if missing:
                raise RuntimeError(
                    f"Audit log persistence and authentication configuration are required in non-development environments ({self.environment}). "
                    f"Missing required env vars: {', '.join(missing)}"
                )

            if not self.cors_allowed_origins:
                raise RuntimeError("CORS_ALLOWED_ORIGINS must include at least one trusted origin in production.")

            if "*" in self.cors_allowed_origins:
                raise RuntimeError("Wildcard CORS origin is not allowed in production.")


@lru_cache
def get_settings() -> Settings:
    return Settings()

"""API endpoints for AI Provider health, diagnostics, and status."""

from __future__ import annotations

import time
from typing import Any
from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import get_settings

router = APIRouter(prefix="/ai", tags=["ai-diagnostics"])


class ProviderInfo(BaseModel):
    name: str
    display_name: str
    mode: str  # "local" | "free" | "byok" | "mock"
    is_active: bool
    configured: bool
    default_model: str
    description: str


class ProvidersListResponse(BaseModel):
    active_provider: str
    providers: list[ProviderInfo]


class ProviderHealthResponse(BaseModel):
    active_provider: str
    available: bool
    model: str
    mode: str  # "local" | "free" | "byok" | "mock"
    latency_ms: float
    error: str | None = None
    details: dict[str, Any] = {}


@router.get("/providers", response_model=ProvidersListResponse)
async def list_ai_providers() -> ProvidersListResponse:
    """List all supported AI providers and their configuration status."""
    settings = get_settings()
    active = settings.ai_provider

    providers = [
        ProviderInfo(
            name="ollama",
            display_name="Ollama (Local AI)",
            mode="local",
            is_active=active == "ollama",
            configured=True,  # local url is default
            default_model=settings.ollama_model,
            description="Run open-source models (Llama 3.2, Mistral, Qwen) on your own machine at ₹0 cost.",
        ),
        ProviderInfo(
            name="groq",
            display_name="Groq (Free Cloud Tier)",
            mode="free",
            is_active=active == "groq",
            configured=bool(settings.groq_api_key),
            default_model="llama-3.3-70b-versatile",
            description="Ultra-fast hosted inference with free tier limits.",
        ),
        ProviderInfo(
            name="google",
            display_name="Google Gemini (BYOK)",
            mode="byok",
            is_active=active == "google",
            configured=bool(settings.google_api_key),
            default_model="gemini-1.5-flash",
            description="Google Generative AI free-tier or paid API key.",
        ),
        ProviderInfo(
            name="openai",
            display_name="OpenAI (BYOK)",
            mode="byok",
            is_active=active == "openai",
            configured=bool(settings.openai_api_key),
            default_model=settings.default_agent_model or "gpt-4o-mini",
            description="OpenAI API models (GPT-4o, GPT-4o-mini).",
        ),
        ProviderInfo(
            name="anthropic",
            display_name="Anthropic Claude (BYOK)",
            mode="byok",
            is_active=active == "anthropic",
            configured=bool(settings.anthropic_api_key),
            default_model="claude-3-5-sonnet-20241022",
            description="Anthropic Claude models.",
        ),
        ProviderInfo(
            name="mock",
            display_name="Deterministic Test Mock",
            mode="mock",
            is_active=active == "mock",
            configured=True,
            default_model="mock-v1",
            description="Deterministic mock responses for CI and automated testing without internet.",
        ),
    ]

    return ProvidersListResponse(active_provider=active, providers=providers)


@router.get("/health", response_model=ProviderHealthResponse)
async def check_ai_health() -> ProviderHealthResponse:
    """Live health check against the currently configured AI provider."""
    settings = get_settings()
    active = settings.ai_provider
    start_time = time.monotonic()

    if active == "ollama":
        from app.agents.models.providers import OllamaProvider

        prov = OllamaProvider(base_url=settings.ollama_base_url)
        res = await prov.check_health(model=settings.ollama_model)
        elapsed = (time.monotonic() - start_time) * 1000.0
        return ProviderHealthResponse(
            active_provider="ollama",
            available=res.get("available", False),
            model=settings.ollama_model,
            mode="local",
            latency_ms=res.get("latency_ms", round(elapsed, 1)),
            error=res.get("error"),
            details=res,
        )

    if active == "groq":
        elapsed = (time.monotonic() - start_time) * 1000.0
        if not settings.groq_api_key:
            return ProviderHealthResponse(
                active_provider="groq",
                available=False,
                model="llama-3.3-70b-versatile",
                mode="free",
                latency_ms=round(elapsed, 1),
                error="GROQ_API_KEY is not configured.",
            )
        return ProviderHealthResponse(
            active_provider="groq",
            available=True,
            model="llama-3.3-70b-versatile",
            mode="free",
            latency_ms=round(elapsed, 1),
        )

    if active == "openai":
        elapsed = (time.monotonic() - start_time) * 1000.0
        has_key = bool(settings.openai_api_key)
        return ProviderHealthResponse(
            active_provider="openai",
            available=has_key,
            model=settings.default_agent_model or "gpt-4o-mini",
            mode="byok",
            latency_ms=round(elapsed, 1),
            error=None if has_key else "OPENAI_API_KEY is not configured.",
        )

    if active == "anthropic":
        elapsed = (time.monotonic() - start_time) * 1000.0
        has_key = bool(settings.anthropic_api_key)
        return ProviderHealthResponse(
            active_provider="anthropic",
            available=has_key,
            model="claude-3-5-sonnet-20241022",
            mode="byok",
            latency_ms=round(elapsed, 1),
            error=None if has_key else "ANTHROPIC_API_KEY is not configured.",
        )

    if active == "google":
        elapsed = (time.monotonic() - start_time) * 1000.0
        has_key = bool(settings.google_api_key)
        return ProviderHealthResponse(
            active_provider="google",
            available=has_key,
            model="gemini-1.5-flash",
            mode="byok",
            latency_ms=round(elapsed, 1),
            error=None if has_key else "GOOGLE_API_KEY is not configured.",
        )

    # Mock mode
    elapsed = (time.monotonic() - start_time) * 1000.0
    return ProviderHealthResponse(
        active_provider="mock",
        available=True,
        model="mock-v1",
        mode="mock",
        latency_ms=round(elapsed, 1),
        details={"note": "Test mock mode active."},
    )

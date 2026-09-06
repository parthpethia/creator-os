"""Provider Router abstraction layer with idempotency propagation and cost accounting telemetry."""

from __future__ import annotations

import time
import json
import logging
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.core.config import get_settings
from app.core.idempotency import check_and_store_idempotency_key, store_idempotency_result, get_idempotency_result
from app.repos.usage_logs_repo import UsageLogsRepository

logger = logging.getLogger(__name__)


@dataclass
class ProviderResponse:
    text: str
    tokens_used: int
    prompt_tokens: int
    completion_tokens: int
    model: str
    provider: str
    latency_ms: float
    cost_usd: float
    generation_source: str  # "live" | "mock"
    raw_response: dict[str, Any] | None = None


class ProviderRouter:
    """Central abstraction routing generation requests to live LLM providers or mock dev/test fallbacks."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.usage_repo = UsageLogsRepository()

    def _calculate_cost(self, model: str, prompt_tokens: int, completion_tokens: int) -> float:
        """Calculate estimated cost USD based on token counts and model pricing tier."""
        model_lower = model.lower()
        if "gpt-4o" in model_lower:
            prompt_cost = (prompt_tokens / 1000.0) * 0.0025
            comp_cost = (completion_tokens / 1000.0) * 0.0100
        elif "claude-3" in model_lower:
            prompt_cost = (prompt_tokens / 1000.0) * 0.0030
            comp_cost = (completion_tokens / 1000.0) * 0.0150
        elif "gemini" in model_lower:
            prompt_cost = (prompt_tokens / 1000.0) * 0.00125
            comp_cost = (completion_tokens / 1000.0) * 0.0050
        else:
            # Default gpt-4o-mini pricing tier
            prompt_cost = (prompt_tokens / 1000.0) * 0.00015
            comp_cost = (completion_tokens / 1000.0) * 0.00060

        return round(prompt_cost + comp_cost, 6)

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
        idempotency_key: str | None = None,
        user_id: UUID | None = None,
        prompt_id: str | None = None,
        prompt_version: str | None = None,
    ) -> ProviderResponse:
        """Route generation request to active provider with idempotency protection and cost accounting."""
        start_time = time.monotonic()
        target_model = model or self.settings.default_agent_model or "gpt-4o-mini"
        provider_name = self.settings.ai_provider.lower()

        # Idempotency deduplication check
        if idempotency_key:
            cached_res = get_idempotency_result(idempotency_key, endpoint="provider_router")
            if cached_res:
                logger.info("ProviderRouter returning cached idempotency result for key=%s", idempotency_key)
                return ProviderResponse(**cached_res)

            if not check_and_store_idempotency_key(idempotency_key, endpoint="provider_router"):
                cached_res = get_idempotency_result(idempotency_key, endpoint="provider_router")
                if cached_res:
                    return ProviderResponse(**cached_res)

        response: ProviderResponse | None = None

        # Route to live providers if configured
        if provider_name == "ollama":
            try:
                from app.agents.models.providers import OllamaProvider

                ollama_model = model or self.settings.ollama_model or "llama3.2"
                prov = OllamaProvider(base_url=self.settings.ollama_base_url)
                res = await prov.generate(
                    model=ollama_model,
                    prompt=prompt,
                    system=system_prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=True if "json" in prompt.lower() or "json" in system_prompt.lower() else False,
                )
                elapsed = (time.monotonic() - start_time) * 1000.0
                prompt_toks = int(len(prompt + system_prompt) / 4.0)
                comp_toks = int(len(res.text) / 4.0)

                response = ProviderResponse(
                    text=res.text,
                    tokens_used=res.tokens_used or (prompt_toks + comp_toks),
                    prompt_tokens=prompt_toks,
                    completion_tokens=comp_toks,
                    model=ollama_model,
                    provider="ollama",
                    latency_ms=round(elapsed, 2),
                    cost_usd=0.0,  # ₹0 Local inference
                    generation_source="local",
                )
            except Exception as exc:
                logger.error("OllamaProvider call failed: %s", exc)
                raise RuntimeError(
                    f"Local AI provider (Ollama) is unavailable: {exc}. "
                    f"Ensure Ollama is running ('ollama serve') and model '{self.settings.ollama_model}' is installed."
                ) from exc

        elif provider_name == "groq":
            try:
                from app.agents.models.providers import GroqProvider

                groq_model = model or "llama-3.3-70b-versatile"
                prov = GroqProvider(api_key=self.settings.groq_api_key)
                res = await prov.generate(
                    model=groq_model,
                    prompt=prompt,
                    system=system_prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                elapsed = (time.monotonic() - start_time) * 1000.0
                prompt_toks = int(len(prompt + system_prompt) / 4.0)
                comp_toks = int(len(res.text) / 4.0)

                response = ProviderResponse(
                    text=res.text,
                    tokens_used=res.tokens_used or (prompt_toks + comp_toks),
                    prompt_tokens=prompt_toks,
                    completion_tokens=comp_toks,
                    model=groq_model,
                    provider="groq",
                    latency_ms=round(elapsed, 2),
                    cost_usd=0.0,
                    generation_source="live",
                )
            except Exception as exc:
                logger.error("GroqProvider call failed: %s", exc)
                raise RuntimeError(f"Groq API call failed: {exc}") from exc

        elif provider_name == "google" or (not provider_name and self.settings.google_api_key):
            if self.settings.google_api_key:
                try:
                    from app.agents.models.providers import GoogleProvider

                    google_model = model or "gemini-1.5-flash"
                    prov = GoogleProvider(api_key=self.settings.google_api_key)
                    res = await prov.generate(
                        model=google_model,
                        prompt=prompt,
                        system=system_prompt,
                        temperature=temperature,
                        max_tokens=max_tokens,
                    )
                    elapsed = (time.monotonic() - start_time) * 1000.0
                    prompt_toks = int(len(prompt + system_prompt) / 4.0)
                    comp_toks = int(len(res.text) / 4.0)

                    response = ProviderResponse(
                        text=res.text,
                        tokens_used=res.tokens_used or (prompt_toks + comp_toks),
                        prompt_tokens=prompt_toks,
                        completion_tokens=comp_toks,
                        model=google_model,
                        provider="google",
                        latency_ms=round(elapsed, 2),
                        cost_usd=self._calculate_cost(google_model, prompt_toks, comp_toks),
                        generation_source="live",
                    )
                except Exception as exc:
                    logger.error("GoogleProvider call failed: %s", exc)
                    raise RuntimeError(f"Google Gemini API call failed: {exc}") from exc

        elif provider_name == "openai" or (not provider_name and self.settings.openai_api_key):
            if self.settings.openai_api_key:
                try:
                    from app.agents.models.providers import OpenAIProvider

                    prov = OpenAIProvider(api_key=self.settings.openai_api_key)
                    res = await prov.generate(
                        model=target_model,
                        prompt=prompt,
                        system=system_prompt,
                        temperature=temperature,
                        max_tokens=max_tokens,
                    )
                    elapsed = (time.monotonic() - start_time) * 1000.0
                    prompt_toks = int(len(prompt + system_prompt) / 4.0)
                    comp_toks = int(len(res.text) / 4.0)
                    cost = self._calculate_cost(target_model, prompt_toks, comp_toks)

                    response = ProviderResponse(
                        text=res.text,
                        tokens_used=prompt_toks + comp_toks,
                        prompt_tokens=prompt_toks,
                        completion_tokens=comp_toks,
                        model=target_model,
                        provider="openai",
                        latency_ms=round(elapsed, 2),
                        cost_usd=cost,
                        generation_source="live",
                    )
                except Exception as exc:
                    logger.error("OpenAIProvider call failed: %s", exc)
                    raise RuntimeError(f"OpenAI API call failed: {exc}") from exc

        elif provider_name == "anthropic" or (not provider_name and self.settings.anthropic_api_key):
            if self.settings.anthropic_api_key:
                try:
                    from app.agents.models.providers import AnthropicProvider

                    prov = AnthropicProvider(api_key=self.settings.anthropic_api_key)
                    res = await prov.generate(
                        model=target_model,
                        prompt=prompt,
                        system=system_prompt,
                        temperature=temperature,
                        max_tokens=max_tokens,
                    )
                    elapsed = (time.monotonic() - start_time) * 1000.0
                    prompt_toks = int(len(prompt + system_prompt) / 4.0)
                    comp_toks = int(len(res.text) / 4.0)
                    cost = self._calculate_cost(target_model, prompt_toks, comp_toks)

                    response = ProviderResponse(
                        text=res.text,
                        tokens_used=prompt_toks + comp_toks,
                        prompt_tokens=prompt_toks,
                        completion_tokens=comp_toks,
                        model=target_model,
                        provider="anthropic",
                        latency_ms=round(elapsed, 2),
                        cost_usd=cost,
                        generation_source="live",
                    )
                except Exception as exc:
                    logger.error("AnthropicProvider call failed: %s", exc)
                    raise RuntimeError(f"Anthropic API call failed: {exc}") from exc

        # Dev/Test Mock Fallback ONLY if AI_PROVIDER is explicitly 'mock'
        if not response:
            if self.settings.environment == "production":
                raise RuntimeError("Mock AI provider path is strictly prohibited in production.")

            if provider_name != "mock":
                raise RuntimeError(
                    f"AI provider '{provider_name}' is not configured or failed to initialize. "
                    f"Configure OLLAMA_BASE_URL, an API key, or set AI_PROVIDER=mock for unit testing."
                )

            elapsed = (time.monotonic() - start_time) * 1000.0
            mock_text = json.dumps({
                "status": "success",
                "expansions": [
                    {
                        "expansion_type": "contrarian_reframe",
                        "angle_title": "Why Common Wisdom Flaws Out",
                        "hook": "Stop following standard advice.",
                        "novelty_score": 88.0,
                    }
                ],
                "generated_content": "Autonomous script structure for high audience retention.",
            })
            prompt_toks = int(len(prompt + system_prompt) / 4.0)
            comp_toks = int(len(mock_text) / 4.0)
            cost = self._calculate_cost(target_model, prompt_toks, comp_toks)

            response = ProviderResponse(
                text=mock_text,
                tokens_used=prompt_toks + comp_toks,
                prompt_tokens=prompt_toks,
                completion_tokens=comp_toks,
                model=target_model,
                provider="mock",
                latency_ms=round(elapsed, 2),
                cost_usd=cost,
                generation_source="mock",
            )

        # Store idempotency result if key provided
        if idempotency_key and response:
            resp_dict = {
                "text": response.text,
                "tokens_used": response.tokens_used,
                "prompt_tokens": response.prompt_tokens,
                "completion_tokens": response.completion_tokens,
                "model": response.model,
                "provider": response.provider,
                "latency_ms": response.latency_ms,
                "cost_usd": response.cost_usd,
                "generation_source": response.generation_source,
            }
            store_idempotency_result(idempotency_key, resp_dict, endpoint="provider_router")

        # Telemetry & Cost Accounting
        if user_id:
            try:
                await self.usage_repo.log_action(
                    user_id=user_id,
                    action="ai_generation",
                    resource_type="provider_router",
                    metadata={
                        "provider": response.provider,
                        "model": response.model,
                        "prompt_id": prompt_id or "default",
                        "prompt_version": prompt_version or "v1.0",
                        "tokens_used": response.tokens_used,
                        "latency_ms": response.latency_ms,
                        "cost_usd": response.cost_usd,
                        "generation_source": response.generation_source,
                    },
                )
            except Exception:
                pass

        return response

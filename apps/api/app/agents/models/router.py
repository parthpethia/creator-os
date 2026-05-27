"""Sprint 9: Model Router.

`ModelRouter.route(task_type, complexity, latency_budget)` picks the best
provider/model combination based on configured capabilities, cost and latency
budgets, and runtime availability. Fallbacks cascade automatically.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum
from functools import lru_cache
from typing import Any, Awaitable, Callable

from app.agents.models.providers import (
    AnthropicProvider,
    GoogleProvider,
    MockProvider,
    ModelProvider,
    OpenAIProvider,
    ProviderResponse,
)
from app.core.config import get_settings

logger = logging.getLogger(__name__)


class ModelCapability(str, Enum):
    REASONING = "reasoning"
    CREATIVITY = "creativity"
    JSON_STRUCTURE = "json_structure"
    LONG_CONTEXT = "long_context"
    SPEED = "speed"
    LOW_COST = "low_cost"


@dataclass(frozen=True)
class ModelDescriptor:
    provider: str
    model: str
    capabilities: set[ModelCapability]
    cost_per_1k_tokens: float
    latency_p50_ms: float
    max_tokens: int = 4096


@dataclass
class ModelHandle:
    descriptor: ModelDescriptor
    generate: Callable[..., Awaitable[ProviderResponse]]
    fallback_chain: list[ModelDescriptor] = field(default_factory=list)


# Default catalog - in absence of API keys these all fall back to mock providers.
DEFAULT_CATALOG: list[ModelDescriptor] = [
    ModelDescriptor(
        provider="openai",
        model="gpt-4o-mini",
        capabilities={ModelCapability.SPEED, ModelCapability.LOW_COST, ModelCapability.JSON_STRUCTURE},
        cost_per_1k_tokens=0.00015,
        latency_p50_ms=900,
    ),
    ModelDescriptor(
        provider="openai",
        model="gpt-4o",
        capabilities={
            ModelCapability.REASONING,
            ModelCapability.CREATIVITY,
            ModelCapability.JSON_STRUCTURE,
        },
        cost_per_1k_tokens=0.005,
        latency_p50_ms=2000,
    ),
    ModelDescriptor(
        provider="anthropic",
        model="claude-3-5-haiku",
        capabilities={ModelCapability.SPEED, ModelCapability.LOW_COST, ModelCapability.CREATIVITY},
        cost_per_1k_tokens=0.0008,
        latency_p50_ms=1200,
    ),
    ModelDescriptor(
        provider="anthropic",
        model="claude-3-5-sonnet",
        capabilities={
            ModelCapability.REASONING,
            ModelCapability.CREATIVITY,
            ModelCapability.LONG_CONTEXT,
        },
        cost_per_1k_tokens=0.003,
        latency_p50_ms=2200,
    ),
    ModelDescriptor(
        provider="google",
        model="gemini-1.5-flash",
        capabilities={ModelCapability.SPEED, ModelCapability.LOW_COST, ModelCapability.LONG_CONTEXT},
        cost_per_1k_tokens=0.000075,
        latency_p50_ms=800,
    ),
    ModelDescriptor(
        provider="google",
        model="gemini-1.5-pro",
        capabilities={
            ModelCapability.REASONING,
            ModelCapability.LONG_CONTEXT,
            ModelCapability.JSON_STRUCTURE,
        },
        cost_per_1k_tokens=0.0035,
        latency_p50_ms=2400,
    ),
]


TASK_REQUIREMENTS: dict[str, set[ModelCapability]] = {
    "strategy": {ModelCapability.REASONING},
    "trend_analysis": {ModelCapability.REASONING, ModelCapability.JSON_STRUCTURE},
    "script_generation": {ModelCapability.CREATIVITY},
    "review": {ModelCapability.REASONING, ModelCapability.JSON_STRUCTURE},
    "memory_summary": {ModelCapability.LONG_CONTEXT},
    "quick_classify": {ModelCapability.SPEED, ModelCapability.LOW_COST},
}


class ModelRouter:
    """Routes model requests to providers based on task, complexity, and budget."""

    def __init__(
        self,
        providers: dict[str, ModelProvider] | None = None,
        catalog: list[ModelDescriptor] | None = None,
    ) -> None:
        settings = get_settings()
        self._providers: dict[str, ModelProvider] = providers or {
            "openai": OpenAIProvider(settings.openai_api_key or None),
            "anthropic": AnthropicProvider(settings.anthropic_api_key or None),
            "google": GoogleProvider(getattr(settings, "google_api_key", None) or None),
            "mock": MockProvider(),
        }
        self._catalog = catalog or DEFAULT_CATALOG
        self._stats: dict[str, dict[str, Any]] = {}

    def list_models(self) -> list[dict[str, Any]]:
        return [
            {
                "provider": d.provider,
                "model": d.model,
                "capabilities": sorted(c.value for c in d.capabilities),
                "cost_per_1k_tokens": d.cost_per_1k_tokens,
                "latency_p50_ms": d.latency_p50_ms,
                "max_tokens": d.max_tokens,
            }
            for d in self._catalog
        ]

    def get_stats(self) -> dict[str, Any]:
        return {key: dict(value) for key, value in self._stats.items()}

    def routing_analytics(self) -> dict[str, Any]:
        from app.agents.models.routing_intelligence import get_routing_intelligence

        return {
            "runtime_stats": self.get_stats(),
            "effectiveness": get_routing_intelligence().effectiveness_report(),
        }

    async def route(
        self,
        task_type: str,
        complexity: str = "medium",
        latency_budget_ms: int | None = None,
        max_cost_per_1k: float | None = None,
        require_json: bool = False,
    ) -> ModelHandle:
        """Select a model that satisfies the task requirements and budgets."""
        required: set[ModelCapability] = set(TASK_REQUIREMENTS.get(task_type, set()))
        if require_json:
            required.add(ModelCapability.JSON_STRUCTURE)
        if complexity == "low":
            required.add(ModelCapability.SPEED)
        elif complexity == "high":
            required.add(ModelCapability.REASONING)

        scored: list[tuple[float, ModelDescriptor]] = []
        for descriptor in self._catalog:
            if not required.issubset(descriptor.capabilities):
                continue
            if latency_budget_ms and descriptor.latency_p50_ms > latency_budget_ms:
                continue
            if max_cost_per_1k and descriptor.cost_per_1k_tokens > max_cost_per_1k:
                continue
            score = 0.0
            score += 1.0 - (descriptor.cost_per_1k_tokens / 0.01)
            score += 1.0 - (descriptor.latency_p50_ms / 5000.0)
            score += len(descriptor.capabilities & required) * 0.5
            try:
                from app.agents.models.routing_intelligence import get_routing_intelligence

                score += get_routing_intelligence().routing_weight_bonus(
                    task_type, descriptor.provider, descriptor.model
                )
            except Exception:
                pass
            scored.append((score, descriptor))

        scored.sort(key=lambda t: t[0], reverse=True)
        chosen: ModelDescriptor | None = scored[0][1] if scored else None

        if chosen is None:
            # Pure fallback to first catalog entry
            chosen = self._catalog[0]
            logger.warning("No model matched constraints for task=%s; using %s/%s", task_type, chosen.provider, chosen.model)

        fallback_chain = [d for _, d in scored[1:4]]
        provider = self._providers.get(chosen.provider) or self._providers["mock"]

        async def _call(
            prompt: str,
            *,
            max_tokens: int = 512,
            temperature: float = 0.7,
            system: str | None = None,
            json_mode: bool = False,
        ) -> ProviderResponse:
            try:
                response = await provider.generate(
                    chosen.model,
                    prompt,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    system=system,
                    json_mode=json_mode,
                )
                self._record(chosen, response.tokens_used, success=True)
                return response
            except Exception as exc:
                logger.warning("Primary provider %s failed: %s", chosen.provider, exc)
                for fb in fallback_chain:
                    fb_provider = self._providers.get(fb.provider) or self._providers["mock"]
                    try:
                        response = await fb_provider.generate(
                            fb.model,
                            prompt,
                            max_tokens=max_tokens,
                            temperature=temperature,
                            system=system,
                            json_mode=json_mode,
                        )
                        self._record(fb, response.tokens_used, success=True, fallback_from=chosen.model)
                        return response
                    except Exception as fexc:
                        logger.warning("Fallback %s/%s failed: %s", fb.provider, fb.model, fexc)
                # Last resort
                mock = await self._providers["mock"].generate(
                    "mock-fallback", prompt, max_tokens=max_tokens, temperature=temperature
                )
                self._record(chosen, mock.tokens_used, success=False)
                return mock

        return ModelHandle(descriptor=chosen, generate=_call, fallback_chain=fallback_chain)

    def _record(
        self,
        descriptor: ModelDescriptor,
        tokens_used: int,
        success: bool,
        fallback_from: str | None = None,
    ) -> None:
        key = f"{descriptor.provider}/{descriptor.model}"
        stat = self._stats.setdefault(
            key,
            {"calls": 0, "tokens": 0, "failures": 0, "fallbacks": 0, "cost_estimate": 0.0},
        )
        stat["calls"] += 1
        stat["tokens"] += tokens_used
        stat["cost_estimate"] += (tokens_used / 1000.0) * descriptor.cost_per_1k_tokens
        if not success:
            stat["failures"] += 1
        if fallback_from:
            stat["fallbacks"] += 1


@lru_cache
def get_model_router() -> ModelRouter:
    return ModelRouter()

"""Sprint 9: Model providers.

These provide an `async generate` interface for the router. Real network calls
are guarded by feature flags / API keys; in their absence each provider falls
back to a deterministic mock response so the workflow always returns structured
output.
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)


class ProviderResponse:
    __slots__ = ("text", "tokens_used", "model", "provider", "metadata")

    def __init__(
        self,
        text: str,
        tokens_used: int,
        model: str,
        provider: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.text = text
        self.tokens_used = tokens_used
        self.model = model
        self.provider = provider
        self.metadata = metadata or {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "tokens_used": self.tokens_used,
            "model": self.model,
            "provider": self.provider,
            "metadata": self.metadata,
        }


class ModelProvider(ABC):
    name: str = "abstract"

    @abstractmethod
    async def generate(
        self,
        model: str,
        prompt: str,
        *,
        max_tokens: int = 512,
        temperature: float = 0.7,
        system: str | None = None,
        json_mode: bool = False,
    ) -> ProviderResponse: ...


class MockProvider(ModelProvider):
    """Deterministic mock provider used when no API keys are configured."""

    name = "mock"

    async def generate(
        self,
        model: str,
        prompt: str,
        *,
        max_tokens: int = 512,
        temperature: float = 0.7,
        system: str | None = None,
        json_mode: bool = False,
    ) -> ProviderResponse:
        snippet = prompt[:120].strip().replace("\n", " ")
        response_text = f"[mock:{model}] structured response for: {snippet}"
        return ProviderResponse(
            text=response_text,
            tokens_used=min(max_tokens, max(64, len(prompt.split()) + 32)),
            model=model,
            provider=self.name,
            metadata={"correlation": uuid4().hex, "json_mode": json_mode},
        )


class OpenAIProvider(ModelProvider):
    name = "openai"

    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = api_key
        self._mock = MockProvider()

    async def generate(
        self,
        model: str,
        prompt: str,
        *,
        max_tokens: int = 512,
        temperature: float = 0.7,
        system: str | None = None,
        json_mode: bool = False,
    ) -> ProviderResponse:
        if not self._api_key:
            mock = await self._mock.generate(
                model=model,
                prompt=prompt,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system,
                json_mode=json_mode,
            )
            mock.provider = "openai_mock"
            return mock

        try:
            import httpx

            url = "https://api.openai.com/v1/chat/completions"
            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": prompt})
            payload: dict[str, Any] = {
                "model": model,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
            if json_mode:
                payload["response_format"] = {"type": "json_object"}
            headers = {
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            }
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
                data = resp.json()
                text = data["choices"][0]["message"]["content"]
                tokens_used = data.get("usage", {}).get("total_tokens", 0)
                return ProviderResponse(
                    text=text,
                    tokens_used=tokens_used,
                    model=model,
                    provider=self.name,
                    metadata={"id": data.get("id")},
                )
        except Exception as exc:
            logger.warning("OpenAI request failed, falling back to mock: %s", exc)
            mock = await self._mock.generate(
                model=model,
                prompt=prompt,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system,
                json_mode=json_mode,
            )
            mock.provider = "openai_fallback"
            return mock


class AnthropicProvider(ModelProvider):
    name = "anthropic"

    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = api_key
        self._mock = MockProvider()

    async def generate(
        self,
        model: str,
        prompt: str,
        *,
        max_tokens: int = 512,
        temperature: float = 0.7,
        system: str | None = None,
        json_mode: bool = False,
    ) -> ProviderResponse:
        if not self._api_key:
            mock = await self._mock.generate(
                model=model,
                prompt=prompt,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system,
                json_mode=json_mode,
            )
            mock.provider = "anthropic_mock"
            return mock

        try:
            import httpx

            url = "https://api.anthropic.com/v1/messages"
            payload: dict[str, Any] = {
                "model": model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": [{"role": "user", "content": prompt}],
            }
            if system:
                payload["system"] = system
            headers = {
                "x-api-key": self._api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            }
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
                data = resp.json()
                text_parts = [p.get("text", "") for p in data.get("content", [])]
                tokens_used = sum(data.get("usage", {}).get(k, 0) for k in ("input_tokens", "output_tokens"))
                return ProviderResponse(
                    text="".join(text_parts),
                    tokens_used=tokens_used,
                    model=model,
                    provider=self.name,
                    metadata={"id": data.get("id")},
                )
        except Exception as exc:
            logger.warning("Anthropic request failed, falling back to mock: %s", exc)
            mock = await self._mock.generate(
                model=model,
                prompt=prompt,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system,
                json_mode=json_mode,
            )
            mock.provider = "anthropic_fallback"
            return mock


class GoogleProvider(ModelProvider):
    name = "google"

    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = api_key
        self._mock = MockProvider()

    async def generate(
        self,
        model: str,
        prompt: str,
        *,
        max_tokens: int = 512,
        temperature: float = 0.7,
        system: str | None = None,
        json_mode: bool = False,
    ) -> ProviderResponse:
        if not self._api_key:
            mock = await self._mock.generate(
                model=model,
                prompt=prompt,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system,
                json_mode=json_mode,
            )
            mock.provider = "google_mock"
            return mock

        try:
            import httpx

            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={self._api_key}"
            )
            payload: dict[str, Any] = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": temperature,
                    "maxOutputTokens": max_tokens,
                },
            }
            if system:
                payload["systemInstruction"] = {"parts": [{"text": system}]}
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
                candidates = data.get("candidates", [])
                text = ""
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    text = "".join(p.get("text", "") for p in parts)
                tokens_used = data.get("usageMetadata", {}).get("totalTokenCount", 0)
                return ProviderResponse(
                    text=text,
                    tokens_used=tokens_used,
                    model=model,
                    provider=self.name,
                    metadata={"safety": data.get("promptFeedback", {})},
                )
        except Exception as exc:
            logger.warning("Google request failed, falling back to mock: %s", exc)
            mock = await self._mock.generate(
                model=model,
                prompt=prompt,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system,
                json_mode=json_mode,
            )
            mock.provider = "google_fallback"
            return mock


class OllamaProvider(ModelProvider):
    """Local inference provider via Ollama (₹0 cost)."""

    name = "ollama"

    def __init__(self, base_url: str = "http://localhost:11434") -> None:
        self._base_url = base_url.rstrip("/")

    async def check_health(self, model: str = "llama3.2") -> dict[str, Any]:
        """Check if local Ollama daemon is responsive and model is available."""
        import time
        import httpx

        start = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{self._base_url}/api/tags")
                elapsed = (time.monotonic() - start) * 1000.0
                if resp.status_code == 200:
                    models = [m.get("name", "") for m in resp.json().get("models", [])]
                    model_found = any(model in m for m in models)
                    return {
                        "available": True,
                        "latency_ms": round(elapsed, 1),
                        "model": model,
                        "model_installed": model_found,
                        "installed_models": models,
                    }
                return {"available": False, "error": f"Ollama HTTP {resp.status_code}"}
        except Exception as exc:
            return {"available": False, "error": str(exc)}

    async def generate(
        self,
        model: str,
        prompt: str,
        *,
        max_tokens: int = 1024,
        temperature: float = 0.7,
        system: str | None = None,
        json_mode: bool = False,
    ) -> ProviderResponse:
        import httpx

        url = f"{self._base_url}/v1/chat/completions"
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
                text = data["choices"][0]["message"]["content"]
                tokens_used = data.get("usage", {}).get("total_tokens", 0)
                return ProviderResponse(
                    text=text,
                    tokens_used=tokens_used,
                    model=model,
                    provider=self.name,
                    metadata={"local": True, "base_url": self._base_url},
                )
        except Exception as exc:
            logger.error("Ollama generation failed at %s with model %s: %s", url, model, exc)
            raise RuntimeError(
                f"Local AI provider (Ollama) is unavailable: {exc}. "
                f"Ensure Ollama is running ('ollama serve') and model '{model}' is pulled ('ollama pull {model}')."
            ) from exc


class GroqProvider(ModelProvider):
    """Free/low-cost hosted provider via Groq."""

    name = "groq"

    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = api_key

    async def generate(
        self,
        model: str,
        prompt: str,
        *,
        max_tokens: int = 1024,
        temperature: float = 0.7,
        system: str | None = None,
        json_mode: bool = False,
    ) -> ProviderResponse:
        if not self._api_key:
            raise ValueError("GROQ_API_KEY is required for GroqProvider.")

        import httpx

        url = "https://api.groq.com/openai/v1/chat/completions"
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            tokens_used = data.get("usage", {}).get("total_tokens", 0)
            return ProviderResponse(
                text=text,
                tokens_used=tokens_used,
                model=model,
                provider=self.name,
                metadata={"id": data.get("id")},
            )

"""Embedding service with OpenAI API integration and explicit unavailability semantics.

Generates 1536-dimensional semantic vectors when an OpenAI embedding provider
is configured. For voice ingestion and retrieval, unavailable providers return
``(None, "unavailable", None, tokens)`` so hash vectors are never treated as
semantic embeddings or fake similarity scores.
"""

from __future__ import annotations

import hashlib
import logging
import math

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_DIMENSIONS = 1536
_DEFAULT_EMBEDDING_MODEL = "text-embedding-3-small"


def _hash_to_floats(text: str) -> list[float]:
    """Deterministic unit vector helper retained only for legacy non-semantic callers."""
    floats: list[float] = []
    iteration = 0

    while len(floats) < _DIMENSIONS:
        digest = hashlib.sha256(f"{text}::{iteration}".encode()).digest()
        for i in range(0, len(digest), 4):
            if len(floats) >= _DIMENSIONS:
                break
            raw = int.from_bytes(digest[i : i + 4], "big", signed=False)
            floats.append((raw / 0xFFFFFFFF) * 2.0 - 1.0)
        iteration += 1

    magnitude = math.sqrt(sum(f * f for f in floats))
    if magnitude > 0:
        floats = [f / magnitude for f in floats]

    return floats


class EmbeddingService:
    """Embedding generator integrating OpenAI embeddings with honest availability checks."""

    dimensions: int = _DIMENSIONS
    model_name: str = _DEFAULT_EMBEDDING_MODEL

    def __init__(self) -> None:
        self.settings = get_settings()

    def is_semantic_available(self) -> bool:
        """Return True only when a real embedding provider is configured."""
        return bool(self.settings.openai_api_key) and self.settings.ai_provider.lower() != "mock"

    def get_semantic_embedding(
        self,
        text: str,
    ) -> tuple[list[float] | None, str, str | None, int]:
        """Generate a real semantic embedding or report unavailability.

        Returns ``(vector_or_none, status, model_name_or_none, token_count)`` where
        ``status`` is one of ``"ready" | "unavailable" | "failed"``.
        """
        clean_text = (text or "").strip()
        if not clean_text:
            return (None, "unavailable", None, 0)

        token_estimate = max(1, len(clean_text.split()))
        if not self.is_semantic_available():
            return (None, "unavailable", None, token_estimate)

        try:
            import httpx

            url = "https://api.openai.com/v1/embeddings"
            payload = {
                "model": self.model_name,
                "input": clean_text[:8000],
            }
            headers = {
                "Authorization": f"Bearer {self.settings.openai_api_key}",
                "Content-Type": "application/json",
            }
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
                data = resp.json()
                embedding = data["data"][0]["embedding"]
                tokens = int(data.get("usage", {}).get("total_tokens", token_estimate))
                return (embedding, "ready", self.model_name, tokens)
        except Exception as exc:
            logger.warning("Live embedding call failed (%s); marking embedding failed.", exc)
            return (None, "failed", None, token_estimate)

    def get_embedding_with_meta(self, text: str) -> tuple[list[float], str, int]:
        """Legacy helper returning a vector and ('live'|'mock', tokens)."""
        clean_text = (text or "").strip()
        if not clean_text:
            return ([0.0] * _DIMENSIONS, "mock", 0)

        vector, status, _, tokens = self.get_semantic_embedding(clean_text)
        if vector is not None and status == "ready":
            return (vector, "live", tokens)
        return (_hash_to_floats(clean_text), "mock", tokens)

    def generate_embedding(self, text: str) -> list[float]:
        """Legacy helper returning a 1536-dim vector."""
        vector, _, _ = self.get_embedding_with_meta(text)
        return vector

    def generate_batch(self, texts: list[str]) -> list[list[float]]:
        """Legacy batch helper."""
        return [self.generate_embedding(t) for t in texts]

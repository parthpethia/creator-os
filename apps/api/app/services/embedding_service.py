"""Embedding service with OpenAI API integration and explicit unit vector hash fallback.

Generates 1536-dimensional vectors for pgvector storage and cosine similarity search.
Surfaces generation_source ('live' | 'mock') and token counts.
"""

from __future__ import annotations

import hashlib
import logging
import math
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_DIMENSIONS = 1536


def _hash_to_floats(text: str) -> list[float]:
    """Convert text into a deterministic 1536-dim unit vector.

    Uses iterative SHA-256 hashing to fill all dimensions, then
    normalizes to unit length for valid cosine similarity.
    """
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
    """Embedding generator integrating OpenAI embeddings with deterministic fallback."""

    dimensions: int = _DIMENSIONS

    def __init__(self) -> None:
        self.settings = get_settings()

    def get_embedding_with_meta(self, text: str) -> tuple[list[float], str, int]:
        """Generate an embedding vector and return (vector, generation_source, token_count)."""
        clean_text = text.strip()
        if not clean_text:
            return ([0.0] * _DIMENSIONS, "mock", 0)

        api_key = self.settings.openai_api_key
        provider_setting = self.settings.ai_provider.lower()

        if api_key and provider_setting != "mock":
            try:
                import httpx

                url = "https://api.openai.com/v1/embeddings"
                payload = {
                    "model": "text-embedding-3-small",
                    "input": clean_text[:8000],
                }
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                }
                with httpx.Client(timeout=15.0) as client:
                    resp = client.post(url, json=payload, headers=headers)
                    resp.raise_for_status()
                    data = resp.json()
                    embedding = data["data"][0]["embedding"]
                    tokens = data.get("usage", {}).get("total_tokens", len(clean_text.split()))
                    logger.info("Generated live embedding (tokens=%d, model=text-embedding-3-small)", tokens)
                    return (embedding, "live", tokens)
            except Exception as exc:
                logger.warning("Live embedding call failed, falling back to MOCK_MODE hash vector: %s", exc)

        logger.debug("Generating mock embedding vector via hash for text len %d", len(clean_text))
        token_estimate = max(1, len(clean_text.split()))
        return (_hash_to_floats(clean_text), "mock", token_estimate)

    def generate_embedding(self, text: str) -> list[float]:
        """Generate a single 1536-dim embedding vector from text."""
        vector, _, _ = self.get_embedding_with_meta(text)
        return vector

    def generate_batch(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for multiple texts."""
        return [self.generate_embedding(t) for t in texts]

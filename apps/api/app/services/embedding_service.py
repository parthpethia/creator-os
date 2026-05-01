"""Mock embedding service for the Voice Clone pipeline (MVP).

Generates deterministic 1536-dimensional vectors from content hashes.
Same input always produces the same embedding — useful for testing
and development without incurring API costs.

Swap point: Replace ``generate_embedding`` internals with a call to
``openai.embeddings.create(model="text-embedding-3-small", input=text)``
when ready for production embeddings.
"""

from __future__ import annotations

import hashlib
import math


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
            # Convert 4 bytes to a float in [-1, 1].
            raw = int.from_bytes(digest[i : i + 4], "big", signed=False)
            floats.append((raw / 0xFFFFFFFF) * 2.0 - 1.0)
        iteration += 1

    # L2-normalize to unit vector.
    magnitude = math.sqrt(sum(f * f for f in floats))
    if magnitude > 0:
        floats = [f / magnitude for f in floats]

    return floats


class EmbeddingService:
    """Mock embedding generator (MVP).

    Produces deterministic 1536-dim vectors suitable for pgvector storage
    and cosine similarity search.
    """

    dimensions: int = _DIMENSIONS

    def generate_embedding(self, text: str) -> list[float]:
        """Generate a single embedding vector from text."""
        return _hash_to_floats(text.strip())

    def generate_batch(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for multiple texts."""
        return [self.generate_embedding(t) for t in texts]

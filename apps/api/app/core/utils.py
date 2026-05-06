"""Core utility helpers for CreatorOS API."""

import uuid


def generate_uuid() -> uuid.UUID:
    """Generate a new random UUID v4."""
    return uuid.uuid4()

"""Idempotency-key validation and deduplication using Redis SETNX with fallback.

Enforces single-execution constraints on workflow submissions and metric/feedback ingestion.
"""
from __future__ import annotations

import logging
from typing import Any
from fastapi import Header, HTTPException, Request

from app.core.redis_client import get_redis_client

logger = logging.getLogger(__name__)

_in_memory_idempotency_store: dict[str, float] = {}


def check_and_store_idempotency_key(
    key: str,
    endpoint: str = "default",
    ttl_seconds: int = 3600,
) -> bool:
    """Atomically check and record an idempotency key using Redis SETNX.

    Returns True if the key is new and acquired successfully.
    Returns False if the key has already been processed (duplicate).
    """
    if not key:
        return True

    redis_key = f"idempotency:{endpoint}:{key}"

    # Try Redis SETNX
    try:
        r = get_redis_client()
        if r:
            # set(key, value, nx=True, ex=ttl) returns True if set, None if already exists
            acquired = r.set(redis_key, "1", nx=True, ex=ttl_seconds)
            return bool(acquired)
    except Exception as exc:
        logger.debug("Redis idempotency check error, falling back: %s", exc)

    # In-memory fallback
    import time
    now = time.monotonic()
    # Prune expired keys
    expired = [k for k, exp in _in_memory_idempotency_store.items() if exp < now]
    for k in expired:
        _in_memory_idempotency_store.pop(k, None)

    if redis_key in _in_memory_idempotency_store:
        return False

    _in_memory_idempotency_store[redis_key] = now + ttl_seconds
    return True


def enforce_idempotency(
    request: Request,
    idempotency_key: str | None = None,
    x_idempotency_key: str | None = Header(None, alias="X-Idempotency-Key"),
) -> str | None:
    """FastAPI dependency to validate idempotency headers/query parameters.

    Raises HTTP 409 Conflict if a duplicate submission is detected.
    """
    key = idempotency_key or x_idempotency_key or request.headers.get("Idempotency-Key") or request.headers.get("X-Idempotency-Key")
    if key:
        endpoint = request.url.path
        if not check_and_store_idempotency_key(key, endpoint=endpoint):
            raise HTTPException(
                status_code=409,
                detail=f"Duplicate request. Idempotency key '{key}' has already been processed.",
            )
    return key

"""Idempotency-key validation and deduplication using Redis SETNX with fallback.

Enforces single-execution constraints on workflow submissions and metric/feedback ingestion.
"""
from __future__ import annotations

import logging
from typing import Any
from fastapi import Header, HTTPException, Request

from app.core.redis_client import get_redis_client

import os
import json

logger = logging.getLogger(__name__)

_in_memory_idempotency_store: dict[str, float] = {}
_in_memory_idempotency_results: dict[str, Any] = {}

_IDEMPOTENCY_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".runtime_idempotency_store.json")


def _read_idem_disk() -> dict[str, Any]:
    if os.path.exists(_IDEMPOTENCY_FILE):
        try:
            with open(_IDEMPOTENCY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"keys": {}, "results": {}}


def _write_idem_disk(store: dict[str, Any]) -> None:
    try:
        with open(_IDEMPOTENCY_FILE, "w", encoding="utf-8") as f:
            json.dump(store, f, indent=2)
    except Exception:
        pass


def check_and_store_idempotency_key(
    key: str,
    endpoint: str = "default",
    ttl_seconds: int = 3600,
) -> bool:
    """Atomically check and record an idempotency key using Redis SETNX with fallback.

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
            acquired = r.set(redis_key, "1", nx=True, ex=ttl_seconds)
            return bool(acquired)
    except Exception as exc:
        logger.debug("Redis idempotency check error, falling back: %s", exc)

    # In-memory & disk fallback
    import time
    now = time.monotonic()
    expired = [k for k, exp in _in_memory_idempotency_store.items() if exp < now]
    for k in expired:
        _in_memory_idempotency_store.pop(k, None)
        _in_memory_idempotency_results.pop(k, None)

    disk_store = _read_idem_disk()

    if redis_key in _in_memory_idempotency_store or redis_key in disk_store.get("keys", {}):
        return False

    _in_memory_idempotency_store[redis_key] = now + ttl_seconds
    disk_store.setdefault("keys", {})[redis_key] = time.time() + ttl_seconds
    _write_idem_disk(disk_store)
    return True


def store_idempotency_result(
    key: str,
    result: dict[str, Any],
    endpoint: str = "default",
    ttl_seconds: int = 3600,
) -> None:
    """Store the execution result of an idempotent task or side-effect."""
    if not key:
        return

    redis_key = f"idempotency_res:{endpoint}:{key}"
    try:
        r = get_redis_client()
        if r:
            r.set(redis_key, json.dumps(result), ex=ttl_seconds)
            return
    except Exception as exc:
        logger.debug("Failed to store idempotency result in Redis: %s", exc)

    _in_memory_idempotency_results[redis_key] = result
    disk_store = _read_idem_disk()
    disk_store.setdefault("results", {})[redis_key] = result
    _write_idem_disk(disk_store)


def get_idempotency_result(
    key: str,
    endpoint: str = "default",
) -> dict[str, Any] | None:
    """Retrieve cached execution result for a previously processed idempotency key."""
    if not key:
        return None

    redis_key = f"idempotency_res:{endpoint}:{key}"
    try:
        r = get_redis_client()
        if r:
            data = r.get(redis_key)
            if data:
                return json.loads(data)
    except Exception as exc:
        logger.debug("Failed to fetch idempotency result from Redis: %s", exc)

    res = _in_memory_idempotency_results.get(redis_key)
    if not res:
        disk_store = _read_idem_disk()
        res = disk_store.get("results", {}).get(redis_key)
    return res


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
            cached = get_idempotency_result(key, endpoint=endpoint)
            if cached:
                from fastapi.responses import JSONResponse
                raise HTTPException(
                    status_code=409,
                    detail="This request has already been safely processed and recorded to prevent duplicate posting.",
                )
            raise HTTPException(
                status_code=409,
                detail="This request has already been safely processed and recorded to prevent duplicate posting.",
            )
    return key

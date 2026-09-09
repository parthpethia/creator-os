from __future__ import annotations

import time
import logging
from collections import defaultdict
from typing import Any

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware


from app.api.v1.router import router as v1_router
from app.core.config import get_settings
from app.core.redis_client import get_redis_client, check_redis_health

settings = get_settings()
settings.validate_for_runtime()

logger = logging.getLogger(__name__)

# Sprint 8: Telemetry initialization
if settings.otel_enabled:
    try:
        from app.core.telemetry import setup_telemetry
        setup_telemetry(service_name="creator-os-api")
        logger.info("OpenTelemetry initialized")
    except Exception as e:
        logger.warning(f"OpenTelemetry setup failed: {e}")

# ---------------------------------------------------------------------------
# Rate limiting (Redis-backed with in-memory fallback)
# ---------------------------------------------------------------------------

class _TokenBucket:
    """Simple in-memory token-bucket rate limiter for fallback."""

    def __init__(self, rate: float, capacity: int) -> None:
        self.rate = rate  # tokens per second
        self.capacity = capacity
        self.tokens = float(capacity)
        self.last_refill = time.monotonic()

    def consume(self) -> bool:
        now = time.monotonic()
        elapsed = now - self.last_refill
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
        self.last_refill = now
        if self.tokens >= 1.0:
            self.tokens -= 1.0
            return True
        return False


_general_buckets: dict[str, _TokenBucket] = defaultdict(lambda: _TokenBucket(rate=1.0, capacity=60))
_expensive_buckets: dict[str, _TokenBucket] = defaultdict(lambda: _TokenBucket(rate=10.0 / 60.0, capacity=10))

_EXPENSIVE_PATHS = {
    "/api/v1/dna/analyze",
    "/api/v1/ideas/generate",
    "/api/v1/scripts/generate",
    "/api/v1/scripts/upload",
    "/api/v1/voice/ingest",
    "/api/v1/trends/refresh",
    "/api/v1/agents/execute",
    "/api/v1/agents/workflow",
}


def _check_redis_rate_limit(client_ip: str, key_prefix: str, limit: int, window_seconds: int = 60) -> bool:
    """Check rate limit using Redis fixed window counter.

    Returns True if request is ALLOWED, False if EXCEEDED.
    """
    try:
        r = get_redis_client()
        if not r:
            return True  # Fallback to in-memory

        current_window = int(time.time() / window_seconds)
        redis_key = f"rate_limit:{key_prefix}:{client_ip}:{current_window}"
        pipe = r.pipeline()
        pipe.incr(redis_key)
        pipe.expire(redis_key, window_seconds + 5)
        results = pipe.execute()
        count = results[0]
        return count <= limit
    except Exception as exc:
        logger.debug("Redis rate limit check error: %s", exc)
        return True  # Fallback to in-memory if Redis error


class RateLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        client = scope.get("client")
        client_ip = client[0] if client else "unknown"
        path = scope.get("path", "")

        # Fast-path OPTIONS requests to avoid rate-limiting preflights
        if scope["method"] == "OPTIONS" or client_ip == "testclient" or settings.environment == "test":
            return await self.app(scope, receive, send)

        r = get_redis_client()
        if r is not None:
            # Shared Redis-backed rate limiting across replicas
            if path in _EXPENSIVE_PATHS:
                if not _check_redis_rate_limit(client_ip, "exp", limit=10):
                    response = Response(
                        content='{"detail":"Rate limit exceeded. Please slow down."}',
                        status_code=429,
                        media_type="application/json",
                    )
                    return await response(scope, receive, send)
            if not _check_redis_rate_limit(client_ip, "gen", limit=60):
                response = Response(
                    content='{"detail":"Too many requests. Please try again shortly."}',
                    status_code=429,
                    media_type="application/json",
                )
                return await response(scope, receive, send)
        else:
            # Fallback in-memory rate limiting when Redis unavailable
            if path in _EXPENSIVE_PATHS:
                bucket = _expensive_buckets[client_ip]
                if not bucket.consume():
                    response = Response(
                        content='{"detail":"Rate limit exceeded. Please slow down."}',
                        status_code=429,
                        media_type="application/json",
                    )
                    return await response(scope, receive, send)

            bucket_gen = _general_buckets[client_ip]
            if not bucket_gen.consume():
                response = Response(
                    content='{"detail":"Too many requests. Please try again shortly."}',
                    status_code=429,
                    media_type="application/json",
                )
                return await response(scope, receive, send)

        return await self.app(scope, receive, send)


class GlobalAuthenticationMiddleware:
    """Enforce authentication on all protected HTTP endpoints."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        method = scope.get("method", "")
        if method == "OPTIONS":
            return await self.app(scope, receive, send)

        path = scope.get("path", "")
        from app.core.dependencies import is_public_path, verify_access_token_async, get_current_user_id

        if is_public_path(path) or app.dependency_overrides.get(get_current_user_id) is not None:
            return await self.app(scope, receive, send)

        # Extract Authorization header
        headers = dict(scope.get("headers", []))
        auth_header = headers.get(b"authorization", b"").decode("utf-8")

        client = scope.get("client")
        client_ip = client[0] if client else "unknown"

        if not auth_header or not auth_header.lower().startswith("bearer "):
            from app.repos.audit_logs_repo import AuditLogsRepository
            audit_repo = AuditLogsRepository()
            await audit_repo.log_event(
                event_type="auth_failure",
                ip_address=client_ip,
                details={"reason": "Missing or malformed Bearer token", "path": path},
            )
            response = Response(
                content='{"detail":"Missing or malformed Authorization header"}',
                status_code=401,
                media_type="application/json",
            )
            return await response(scope, receive, send)

        token = auth_header.split(" ", 1)[1].strip()
        try:
            user_id = await verify_access_token_async(token, client_ip=client_ip)
            # Store authenticated user in request state if accessible
        except Exception:
            response = Response(
                content='{"detail":"Invalid or expired auth token"}',
                status_code=401,
                media_type="application/json",
            )
            return await response(scope, receive, send)

        return await self.app(scope, receive, send)


# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(GlobalAuthenticationMiddleware)
app.add_middleware(RateLimitMiddleware)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_origin_regex=r"https://.*(\.vercel\.app|\.pethiya\.com)",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _probe_supabase_health() -> bool:
    if settings.environment.lower() in ("development", "test"):
        return False
    try:
        from app.repos.supabase_client import get_supabase_client
        client = get_supabase_client()
        if not client or not client.client:
            return False
        res = client.client.table("users").select("id").limit(1).execute()
        return res is not None
    except Exception:
        return False


@app.get("/")
def root() -> dict[str, Any]:
    """Root endpoint for Railway deployment verification and service discovery."""
    return {
        "status": "ok",
        "service": settings.app_name,
        "health": "/healthz",
    }


@app.get("/healthz")
def healthz() -> dict[str, str]:
    """Health check with shallow DB connectivity probe."""
    if _probe_supabase_health():
        return {"status": "ok", "db": "connected"}
    return {"status": "degraded", "db": "unreachable"}


@app.get("/health")
def health() -> dict[str, Any]:
    """Detailed health check probing Supabase and Redis connectivity."""
    sb_connected = _probe_supabase_health()
    redis_connected = check_redis_health()

    status_str = "ok" if (sb_connected and redis_connected) else "degraded"
    return {
        "status": status_str,
        "supabase": "connected" if sb_connected else "unreachable",
        "redis": "connected" if redis_connected else "unreachable",
    }


@app.get("/ready")
def ready(response: Response) -> dict[str, Any]:
    """Readiness probe checking Supabase and Redis connectivity."""
    sb_ready = _probe_supabase_health()
    redis_ready = check_redis_health()
    is_ready = sb_ready and redis_ready

    if not is_ready:
        response.status_code = status.HTTP_530_SITE_IS_FROZEN if hasattr(status, "HTTP_530_SITE_IS_FROZEN") else 503

    return {
        "ready": is_ready,
        "supabase": "ok" if sb_ready else "unreachable",
        "redis": "ok" if redis_ready else "unreachable",
    }


app.include_router(v1_router, prefix=settings.api_v1_prefix)

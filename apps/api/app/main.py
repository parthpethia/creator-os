import time
import logging
from collections import defaultdict

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import router as v1_router
from app.core.config import get_settings

settings = get_settings()
settings.validate_for_runtime()

# Sprint 8: Telemetry initialization
if settings.otel_enabled:
    try:
        from app.core.telemetry import setup_telemetry
        setup_telemetry(service_name="creator-os-api")
        logging.getLogger(__name__).info("OpenTelemetry initialized")
    except Exception as e:
        logging.getLogger(__name__).warning(f"OpenTelemetry setup failed: {e}")

# ---------------------------------------------------------------------------
# Rate limiting (in-memory, per-IP)
# ---------------------------------------------------------------------------

class _TokenBucket:
    """Simple token-bucket rate limiter."""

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


# General limit: 60 req/min per IP
_general_buckets: dict[str, _TokenBucket] = defaultdict(lambda: _TokenBucket(rate=1.0, capacity=60))
# Expensive endpoints: 10 req/min per IP
_expensive_buckets: dict[str, _TokenBucket] = defaultdict(lambda: _TokenBucket(rate=10.0 / 60.0, capacity=10))

_EXPENSIVE_PATHS = {"/api/v1/dna/analyze", "/api/v1/ideas/generate", "/api/v1/scripts/generate", "/api/v1/scripts/upload", "/api/v1/voice/ingest", "/api/v1/trends/refresh", "/api/v1/agents/execute", "/api/v1/agents/workflow"}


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
        if scope["method"] == "OPTIONS":
            return await self.app(scope, receive, send)

        # Check expensive limit first
        if path in _EXPENSIVE_PATHS:
            bucket = _expensive_buckets[client_ip]
            if not bucket.consume():
                response = Response(
                    content='{"detail":"Rate limit exceeded. Please slow down."}',
                    status_code=429,
                    media_type="application/json",
                )
                return await response(scope, receive, send)

        # General limit
        bucket = _general_buckets[client_ip]
        if not bucket.consume():
            response = Response(
                content='{"detail":"Too many requests. Please try again shortly."}',
                status_code=429,
                media_type="application/json",
            )
            return await response(scope, receive, send)

        return await self.app(scope, receive, send)


# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(RateLimitMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    """Health check with shallow DB connectivity probe."""
    try:
        from app.repos.supabase_client import get_supabase_client
        client = get_supabase_client()
        client.client.table("users").select("id").limit(1).execute()
        return {"status": "ok", "db": "connected"}
    except Exception:
        return {"status": "degraded", "db": "unreachable"}


app.include_router(v1_router, prefix=settings.api_v1_prefix)


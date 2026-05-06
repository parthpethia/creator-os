import time
from collections import defaultdict

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.v1.router import router as v1_router
from app.core.config import get_settings

settings = get_settings()
settings.validate_for_runtime()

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

_EXPENSIVE_PATHS = {"/api/v1/dna/analyze", "/api/v1/ideas/generate", "/api/v1/scripts/generate", "/api/v1/scripts/upload", "/api/v1/voice/ingest"}


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):  # type: ignore[override]
        client_ip = request.client.host if request.client else "unknown"

        # Check expensive limit first
        if request.url.path in _EXPENSIVE_PATHS:
            bucket = _expensive_buckets[client_ip]
            if not bucket.consume():
                return Response(
                    content='{"detail":"Rate limit exceeded. Please slow down."}',
                    status_code=429,
                    media_type="application/json",
                )

        # General limit
        bucket = _general_buckets[client_ip]
        if not bucket.consume():
            return Response(
                content='{"detail":"Too many requests. Please try again shortly."}',
                status_code=429,
                media_type="application/json",
            )

        return await call_next(request)


# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(RateLimitMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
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


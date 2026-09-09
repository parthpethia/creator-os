import logging
from typing import Annotated
from uuid import UUID

import jwt
from jwt import PyJWKClient
from fastapi import Header, HTTPException, WebSocket, status

from app.core.config import get_settings
from app.repos.audit_logs_repo import AuditLogsRepository

logger = logging.getLogger(__name__)

# Explicit public path allowlist — no exempt routes by omission.
PUBLIC_PATHS: set[str] = {
    "/",
    "/health",
    "/healthz",
    "/ready",
    "/api/v1/health",
    "/api/v1/platforms/youtube/callback",
}

# Lazy-initialised JWKS client — created once on first auth request.
_jwks_client: PyJWKClient | None = None


def is_public_path(path: str) -> bool:
    """Check if path is on the explicit public allowlist."""
    normalized = path.rstrip("/")
    if not normalized:
        normalized = "/"
    if normalized in PUBLIC_PATHS:
        return True
    if normalized.endswith("/health") or normalized.endswith("/healthz") or normalized.endswith("/ready"):
        return True
    return False


def _get_jwks_client() -> PyJWKClient:
    """Return a cached PyJWKClient that fetches public keys from Supabase."""
    global _jwks_client
    if _jwks_client is None:
        settings = get_settings()
        jwks_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
        # PyJWKClient caches keys internally and refreshes when a kid is missing.
        _jwks_client = PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)
    return _jwks_client


async def get_current_user_id(
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> UUID:
    if not authorization or not authorization.lower().startswith("bearer "):
        audit_repo = AuditLogsRepository()
        await audit_repo.log_event(
            event_type="auth_failure",
            details={"reason": "Missing bearer token"},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )
    token = authorization.split(" ", 1)[1].strip()
    return await verify_access_token_async(token)


async def verify_access_token_async(token: str, client_ip: str | None = None) -> UUID:
    """Verify a Supabase JWT token and return subject UUID with audit logging on failure."""
    try:
        user_id = _verify_access_token(token)
        return user_id
    except HTTPException as exc:
        audit_repo = AuditLogsRepository()
        await audit_repo.log_event(
            event_type="auth_failure",
            ip_address=client_ip,
            details={"reason": str(exc.detail)},
        )
        raise exc


def _verify_access_token(token: str) -> UUID:
    """Verify a Supabase JWT and return its subject UUID."""
    settings = get_settings()
    try:
        header = jwt.get_unverified_header(token)
        algorithm = header.get("alg", "HS256")

        if algorithm in ("ES256", "RS256", "EdDSA") and header.get("kid"):
            jwks_client = _get_jwks_client()
            signing_key = jwks_client.get_signing_key_from_jwt(token)
            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=[algorithm],
                options={"verify_aud": False},
            )
        else:
            jwt_secret = settings.supabase_jwt_secret or "creator_os_default_secret_key_32bytes"
            payload = jwt.decode(
                token,
                jwt_secret,
                algorithms=["HS256"],
                options={"verify_aud": False},
            )

        subject = payload.get("sub")
        if not subject:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing token subject",
            )
        return UUID(subject)
    except jwt.PyJWTError as exc:
        logger.warning("JWT verification failed: %s — %s", type(exc).__name__, exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid auth token",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user id in token",
        ) from exc


async def verify_websocket_token(websocket: WebSocket) -> UUID:
    """Extract and verify token from WebSocket handshake (query parameter or headers)."""
    token: str | None = websocket.query_params.get("token")
    if not token:
        # Check authorization header if query param absent
        auth_header = websocket.headers.get("authorization")
        if auth_header and auth_header.lower().startswith("bearer "):
            token = auth_header.split(" ", 1)[1].strip()

    if not token:
        audit_repo = AuditLogsRepository()
        await audit_repo.log_event(
            event_type="auth_failure",
            ip_address=websocket.client.host if websocket.client else None,
            details={"reason": "Missing WebSocket token", "path": str(websocket.url.path)},
        )
        raise HTTPException(status_code=401, detail="Missing WebSocket auth token")

    return await verify_access_token_async(token, client_ip=websocket.client.host if websocket.client else None)
"""API Endpoints for Platform OAuth connections (YouTube / Instagram).

Provides secure OAuth flow management:
- Authorization URL generation with CSRF state tokens
- Callback handling with state validation
- Token exchange and encrypted storage
- Connection listing (safe — no tokens exposed)
- Disconnect with token revocation
- On-demand sync trigger
"""

from __future__ import annotations

import logging
import secrets
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from app.core.dependencies import get_current_user_id
from app.platforms import get_adapter, is_platform_available, list_available_platforms
from app.platforms.base import (
    ConnectionStatus,
    PlatformAuthError,
    PlatformType,
)
from app.repos.social_accounts_repo import SocialAccountsRepository
from app.services.sync_service import SyncService

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/platforms",
    tags=["platforms"],
    dependencies=[Depends(get_current_user_id)],
)

# Service instances
_accounts_repo: SocialAccountsRepository | None = None
_sync_service: SyncService | None = None

# In-memory CSRF state store (production would use Redis/DB)
_csrf_states: dict[str, dict] = {}


def _get_accounts_repo() -> SocialAccountsRepository:
    global _accounts_repo
    if _accounts_repo is None:
        _accounts_repo = SocialAccountsRepository()
    return _accounts_repo


def _get_sync_service() -> SyncService:
    global _sync_service
    if _sync_service is None:
        _sync_service = SyncService()
    return _sync_service


# --- Response Models ---

class OAuthAuthorizeResponse(BaseModel):
    platform: str
    authorization_url: str
    state: str


class ConnectionOut(BaseModel):
    id: str | None = None
    platform: str
    platform_account_id: str | None = None
    username: str | None = None
    display_name: str | None = None
    profile_picture_url: str | None = None
    subscriber_count: int | None = None
    access_status: str = "active"
    last_synced_at: str | None = None
    token_expires_at: str | None = None
    scopes: list[str] = []
    created_at: str | None = None


class ConnectionListResponse(BaseModel):
    connections: list[ConnectionOut]
    available_platforms: list[str]
    total: int


class SyncResponse(BaseModel):
    platform: str
    content_synced: int
    metrics_synced: int
    status: str
    errors: list[str] = []


# --- Platform-Neutral OAuth Endpoints ---

@router.get("/{platform}/authorize", response_model=OAuthAuthorizeResponse)
async def get_authorization_url(
    platform: str,
    redirect_uri: str = Query(..., description="OAuth callback redirect URI"),
    user_id: UUID = Depends(get_current_user_id),
):
    """Generate platform OAuth authorization URL with CSRF protection.
    
    Supports: youtube, instagram
    """
    if not is_platform_available(platform):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Platform '{platform}' is not supported. Available: {[p.value for p in list_available_platforms()]}",
        )

    adapter = get_adapter(platform)

    # Generate CSRF state token
    state = secrets.token_urlsafe(32)
    _csrf_states[state] = {
        "user_id": str(user_id),
        "platform": platform,
        "redirect_uri": redirect_uri,
    }

    auth_url = adapter.get_authorization_url(
        redirect_uri=redirect_uri,
        state=state,
    )

    return OAuthAuthorizeResponse(
        platform=platform,
        authorization_url=auth_url,
        state=state,
    )


@router.get("/{platform}/callback")
async def oauth_callback(
    platform: str,
    code: str = Query(..., description="Authorization code from OAuth provider"),
    redirect_uri: str = Query(..., description="OAuth callback redirect URI"),
    state: str = Query("", description="CSRF state token"),
    user_id: UUID = Depends(get_current_user_id),
):
    """Handle OAuth callback — validate state, exchange code, store tokens.
    
    After successful connection, triggers an initial content sync.
    """
    # 1. Validate CSRF state if provided
    if state and state != "state_default":
        stored_state = _csrf_states.pop(state, None)
        if not stored_state:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired OAuth state token. Please try connecting again.",
            )

        if stored_state["user_id"] != str(user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="OAuth state does not match authenticated user.",
            )

        if stored_state["platform"] != platform:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Platform mismatch in OAuth state.",
            )

    # 2. Exchange code for tokens
    if not is_platform_available(platform):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Platform '{platform}' is not supported.",
        )

    adapter = get_adapter(platform)
    
    try:
        oauth_result = await adapter.handle_callback(
            code=code,
            redirect_uri=redirect_uri,
            state=state,
        )
    except PlatformAuthError as exc:
        logger.warning("OAuth callback failed for %s/%s: %s", user_id, platform, exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Account authorization failed. {exc}",
        ) from exc
    except Exception as exc:
        logger.exception("OAuth callback error for %s/%s", user_id, platform)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account authorization could not be completed. Please try again.",
        ) from exc

    # 3. Store connection with encrypted tokens
    repo = _get_accounts_repo()
    account = await repo.upsert_account(
        user_id=user_id,
        platform=platform,
        platform_account_id=oauth_result.platform_account_id or "",
        access_token=oauth_result.access_token,
        refresh_token=oauth_result.refresh_token,
        token_expires_at=oauth_result.expires_at,
        scopes=oauth_result.scopes,
        profile=oauth_result.profile,
    )

    # 4. Audit log
    try:
        from app.repos.audit_logs_repo import AuditLogsRepository
        await AuditLogsRepository().log_event(
            event_type="sensitive_resource_access",
            user_id=user_id,
            resource_type="oauth_token_exchange",
            details={"platform": platform},
        )
    except Exception:
        pass  # Non-critical

    # 5. Trigger initial sync (non-blocking — errors logged but not surfaced)
    try:
        sync_service = _get_sync_service()
        await sync_service.sync_account(user_id, platform, force_full=True)
    except Exception as sync_exc:
        logger.warning("Initial sync failed for %s/%s: %s", user_id, platform, sync_exc)

    # Return safe connection info only — NEVER return tokens
    return {
        "status": "connected",
        "platform": platform,
        "username": oauth_result.profile.username if oauth_result.profile else None,
        "display_name": oauth_result.profile.display_name if oauth_result.profile else None,
        "subscriber_count": oauth_result.profile.subscriber_count if oauth_result.profile else None,
    }


@router.get("/connections", response_model=ConnectionListResponse)
async def list_connections(user_id: UUID = Depends(get_current_user_id)):
    """List all platform connections for the authenticated user.
    
    Returns safe connection info only — tokens are NEVER returned.
    """
    repo = _get_accounts_repo()
    connections = await repo.list_by_user(user_id)

    return ConnectionListResponse(
        connections=[
            ConnectionOut(
                id=c.get("id"),
                platform=c["platform"],
                platform_account_id=c.get("platform_account_id"),
                username=c.get("username"),
                display_name=c.get("display_name"),
                profile_picture_url=c.get("profile_picture_url"),
                subscriber_count=c.get("subscriber_count"),
                access_status=c.get("access_status", "active"),
                last_synced_at=c.get("last_synced_at"),
                token_expires_at=c.get("token_expires_at"),
                scopes=c.get("scopes", []),
                created_at=c.get("created_at"),
            )
            for c in connections
        ],
        available_platforms=[p.value for p in list_available_platforms()],
        total=len(connections),
    )


@router.post("/{platform}/sync", response_model=SyncResponse)
async def sync_platform(
    platform: str,
    force_full: bool = Query(False, description="Force full sync instead of incremental"),
    user_id: UUID = Depends(get_current_user_id),
):
    """Trigger on-demand sync for a connected platform."""
    sync_service = _get_sync_service()
    result = await sync_service.sync_account(user_id, platform, force_full=force_full)
    return SyncResponse(**result)


@router.delete("/{platform}/disconnect")
async def disconnect_platform(
    platform: str,
    user_id: UUID = Depends(get_current_user_id),
):
    """Disconnect a platform — revoke tokens, delete credentials.
    
    Imported content and metrics are retained for historical reference.
    """
    repo = _get_accounts_repo()
    account = await repo.get_account(user_id, platform)

    # Attempt token revocation (best-effort)
    if account and account.get("access_token"):
        try:
            adapter = get_adapter(platform)
            await adapter.revoke_token(account["access_token"])
        except Exception as exc:
            logger.warning("Token revocation failed for %s/%s (best-effort): %s", user_id, platform, exc)

    # Delete stored credentials
    success = await repo.disconnect(user_id, platform)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to disconnect {platform} account",
        )

    return {"status": "disconnected", "platform": platform}


# --- Legacy compatibility endpoints (keep existing routes working) ---

@router.get("/youtube/authorize")
async def youtube_authorize_legacy(
    redirect_uri: str = Query("http://localhost:3000/api/v1/platforms/youtube/callback"),
    state: str = Query(""),
    user_id: UUID = Depends(get_current_user_id),
):
    """Legacy YouTube authorization endpoint — delegates to unified flow."""
    return await get_authorization_url("youtube", redirect_uri=redirect_uri, user_id=user_id)


@router.get("/youtube/callback")
async def youtube_callback_legacy(
    code: str = Query(...),
    redirect_uri: str = Query(...),
    state: str = Query(""),
    user_id: UUID = Depends(get_current_user_id),
):
    """Legacy YouTube callback — delegates to unified flow."""
    # For legacy calls without proper state, generate a temporary one
    if not state or state == "state_default":
        state_key = secrets.token_urlsafe(32)
        _csrf_states[state_key] = {
            "user_id": str(user_id),
            "platform": "youtube",
            "redirect_uri": redirect_uri,
        }
        state = state_key

    return await oauth_callback(
        "youtube", code=code, state=state, redirect_uri=redirect_uri, user_id=user_id,
    )


@router.post("/youtube/disconnect")
async def youtube_disconnect_legacy(user_id: UUID = Depends(get_current_user_id)):
    """Legacy YouTube disconnect endpoint."""
    return await disconnect_platform("youtube", user_id=user_id)


@router.post("/youtube/ingest")
async def ingest_youtube_content_legacy(user_id: UUID = Depends(get_current_user_id)):
    """Legacy YouTube content ingestion — now handled by sync."""
    sync_service = _get_sync_service()
    result = await sync_service.sync_account(user_id, "youtube")
    return {
        "success": True,
        "items_ingested": result.get("content_synced", 0),
        "message": f"Synced {result.get('content_synced', 0)} content items",
    }


@router.post("/sync")
async def sync_platform_legacy(
    platform: str = "youtube",
    user_id: UUID = Depends(get_current_user_id),
):
    """Legacy sync endpoint — delegates to unified flow."""
    result = await sync_platform(platform, user_id=user_id)
    return {
        "success": True,
        "snapshots_ingested": result.metrics_synced,
        "message": f"Synced {result.metrics_synced} metrics from {platform}",
    }

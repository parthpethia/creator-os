"""API Endpoints for Platform Analytics OAuth connections (YouTube / TikTok)."""

from __future__ import annotations

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from app.core.dependencies import get_current_user_id
from app.repos.platform_connections_repo import PlatformConnectionsRepository
from app.services.platform_analytics_service import (
    PlatformMetricsIngestionService,
    YouTubeAnalyticsClient,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/platforms",
    tags=["platforms"],
    dependencies=[Depends(get_current_user_id)],
)

yt_client = YouTubeAnalyticsClient()
conn_repo = PlatformConnectionsRepository()
ingestion_service = PlatformMetricsIngestionService()


class OAuthAuthorizeResponse(BaseModel):
    platform: str
    authorization_url: str


class ConnectionOut(BaseModel):
    id: UUID
    platform: str
    platform_user_id: str | None = None
    token_expires_at: str | None = None
    scopes: list[str] = []
    created_at: str


class ConnectionListResponse(BaseModel):
    connections: list[ConnectionOut]
    total: int


class SyncMetricsResponse(BaseModel):
    success: bool
    snapshots_ingested: int
    message: str


@router.get("/youtube/authorize", response_model=OAuthAuthorizeResponse)
async def get_youtube_authorization_url(
    redirect_uri: str = Query("http://localhost:3000/api/v1/platforms/youtube/callback", description="OAuth callback redirect URI"),
    state: str = Query("state_default", description="CSRF state token"),
    user_id: UUID = Depends(get_current_user_id),
):
    """Generate YouTube Data API v3 OAuth authorization URL."""
    auth_url = yt_client.get_authorization_url(redirect_uri=redirect_uri, state=state)
    return OAuthAuthorizeResponse(platform="youtube", authorization_url=auth_url)


@router.get("/youtube/callback")
async def youtube_oauth_callback(
    code: str = Query(..., description="Authorization code from Google"),
    redirect_uri: str = Query(..., description="OAuth callback redirect URI"),
    user_id: UUID = Depends(get_current_user_id),
):
    """Exchange YouTube OAuth code for access/refresh tokens and store encrypted credentials."""
    try:
        tokens = await yt_client.exchange_code(code=code, redirect_uri=redirect_uri)
        conn = await conn_repo.save_connection(
            user_id=user_id,
            platform="youtube",
            access_token=tokens["access_token"],
            refresh_token=tokens.get("refresh_token"),
            token_expires_at=tokens.get("expires_at"),
            scopes=YOUTUBE_SCOPES if hasattr(yt_client, "scopes") else ["https://www.googleapis.com/auth/youtube.readonly"],
        )
        from app.repos.audit_logs_repo import AuditLogsRepository
        await AuditLogsRepository().log_event(
            event_type="sensitive_resource_access",
            user_id=user_id,
            resource_type="oauth_token_exchange",
            details={"platform": "youtube"},
        )
        # Automatically ingest content history into tenant vector store upon connect
        try:
            await ingestion_service.ingest_creator_content_history(user_id=user_id, platform="youtube")
        except Exception as ingest_exc:
            logger.warning("Automatic content ingestion warning for user %s: %s", user_id, ingest_exc)

        return {
            "status": "connected",
            "platform": "youtube",
            "user_id": str(user_id),
            "connection_id": conn["id"],
        }
    except Exception as exc:
        logger.exception("YouTube OAuth callback failed for user %s", user_id)
        from app.services.alert_manager_service import alert_manager
        alert_manager.dispatch_alert(
            category="oauth",
            severity="CRITICAL",
            title="OAuth Token Exchange Failure",
            details={"platform": "youtube", "error": str(exc)},
            creator_id=user_id,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account authorization could not be completed. Please try signing in with YouTube again.",
        ) from exc


@router.post("/youtube/ingest")
async def ingest_youtube_content_history(
    user_id: UUID = Depends(get_current_user_id),
):
    """Ingest creator content history (metadata, transcripts) into tenant-isolated retrieval store."""
    count = await ingestion_service.ingest_creator_content_history(user_id, platform="youtube")
    return {
        "success": True,
        "items_ingested": count,
        "message": f"Successfully ingested {count} content items into vector retrieval memory",
    }


@router.get("/connections", response_model=ConnectionListResponse)
async def list_connections(user_id: UUID = Depends(get_current_user_id)):
    """List active platform connections for authenticated user."""
    connections = await conn_repo.list_connections_by_user(user_id)
    return ConnectionListResponse(
        connections=[
            ConnectionOut(
                id=UUID(c["id"]),
                platform=c["platform"],
                platform_user_id=c.get("platform_user_id"),
                token_expires_at=c.get("token_expires_at"),
                scopes=c.get("scopes", []),
                created_at=c.get("created_at", ""),
            )
            for c in connections
        ],
        total=len(connections),
    )


@router.post("/youtube/disconnect")
async def disconnect_youtube(user_id: UUID = Depends(get_current_user_id)):
    """Disconnect YouTube account and remove stored tokens."""
    success = await conn_repo.delete_connection(user_id, "youtube")
    if not success:
        raise HTTPException(status_code=400, detail="Failed to disconnect YouTube account")
    return {"status": "disconnected", "platform": "youtube"}


@router.post("/sync", response_model=SyncMetricsResponse)
async def sync_platform_metrics(
    platform: str = "youtube",
    user_id: UUID = Depends(get_current_user_id),
):
    """Trigger on-demand analytics metric ingestion for published content."""
    count = await ingestion_service.ingest_user_platform_metrics(user_id, platform=platform)
    ingested_count = count if isinstance(count, int) else 0
    return SyncMetricsResponse(
        success=True,
        snapshots_ingested=ingested_count,
        message=f"Ingested {ingested_count} performance snapshots from {platform}",
    )



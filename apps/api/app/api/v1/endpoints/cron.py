"""Cron/scheduled job endpoints — Background sync triggers.

Provides endpoints for external cron services (Vercel Cron, GitHub Actions,
etc.) to trigger scheduled social platform syncs.
"""

from __future__ import annotations

import logging
from os import getenv
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Header, status

from app.core.dependencies import get_current_user_id
from app.services.sync_service import SyncService

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/cron",
    tags=["cron"],
)

# Simple bearer token for cron authentication (not user auth)
CRON_SECRET = getenv("CRON_SECRET", "")


def _verify_cron_auth(authorization: str = Header(None)):
    """Verify cron endpoint authentication via bearer token or API key."""
    if not CRON_SECRET:
        # In development, allow unauthenticated cron access
        return

    if not authorization:
        raise HTTPException(status_code=401, detail="Cron authentication required")

    token = authorization.replace("Bearer ", "").strip()
    if token != CRON_SECRET:
        raise HTTPException(status_code=403, detail="Invalid cron authentication")


@router.post("/sync-all")
async def sync_all_accounts(
    platform: str | None = None,
    _auth: None = Depends(_verify_cron_auth),
):
    """Trigger sync for all active social accounts.
    
    Intended for scheduled cron execution (e.g., every 24 hours).
    Refreshes tokens, fetches new content, stores metrics snapshots.
    """
    service = SyncService()
    result = await service.sync_all_active(platform=platform)
    
    logger.info(
        "Scheduled sync complete: %d accounts, %d content, %d metrics, %d errors",
        result["accounts_processed"],
        result["total_content_synced"],
        result["total_metrics_synced"],
        len(result["errors"]),
    )
    
    return result


@router.post("/sync-user")
async def sync_user_account(
    platform: str = "youtube",
    user_id: UUID = Depends(get_current_user_id),
):
    """Trigger sync for a specific user's platform connection.
    
    This is the user-facing "Sync Now" endpoint.
    """
    service = SyncService()
    return await service.sync_account(user_id, platform)

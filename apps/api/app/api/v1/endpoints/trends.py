"""Trend Intelligence API endpoints.

Sprint 7 — Phase 1: Live Trend Intelligence Foundation.

Endpoints:
  GET  /api/v1/trends         — latest trends (optional niche/source filter)
  POST /api/v1/trends/refresh — manually trigger ingestion (authenticated)
  GET  /api/v1/trends/health  — ingestion freshness & source status
"""

from __future__ import annotations

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status

from app.core.dependencies import get_current_user_id
from app.schemas.trends import TrendHealthOut, TrendRefreshResponse, TrendSignalOut
from app.services.factory import trends_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/trends", tags=["trends"])


@router.get("", response_model=list[TrendSignalOut])
async def get_trends(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    niche: Annotated[str | None, Query(max_length=100)] = None,
    source: Annotated[str | None, Query(max_length=50)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> list[TrendSignalOut]:
    """Return the latest live trend signals.

    Supports optional filtering by niche and/or source.
    Returns an empty list (not an error) if no trends are available.
    """
    try:
        return await trends_service.get_trends(
            limit=limit, niche=niche, source=source
        )
    except Exception as exc:
        logger.error("Failed to fetch trends: %s", exc)
        # Honest empty state — never crash on trend fetch failure
        return []


@router.post("/refresh", response_model=TrendRefreshResponse)
async def refresh_trends(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    niche: Annotated[str | None, Query(max_length=100)] = None,
) -> TrendRefreshResponse:
    """Manually trigger trend ingestion across all sources.

    Authenticated only. Runs synchronously (waits for all sources).
    Returns a summary of what succeeded and what failed.
    """
    try:
        return await trends_service.ingest_all_sources(niche=niche)
    except Exception as exc:
        logger.error("Trend refresh failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Trend refresh failed — some sources may be unavailable",
        ) from exc


@router.get("/health", response_model=TrendHealthOut)
async def get_trends_health(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> TrendHealthOut:
    """Return the health status of the trend ingestion pipeline.

    Shows freshness timestamps and per-source status.
    Returns a 'no_data' status if no ingestion has occurred yet.
    """
    try:
        return await trends_service.get_health()
    except Exception as exc:
        logger.error("Trend health check failed: %s", exc)
        return TrendHealthOut(status="no_data")

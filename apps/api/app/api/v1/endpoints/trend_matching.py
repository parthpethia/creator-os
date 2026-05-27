"""Trend-to-Creator Intelligence Matching API endpoints.

Sprint 7 — Phase 2: Personalized Creator Opportunity Engine.

Endpoints:
  GET  /api/v1/trend-matches                — personalized ranked opportunities
  POST /api/v1/trend-matches/refresh        — recompute creator matching
  GET  /api/v1/trend-matches/explanations/{id} — explain WHY trend was recommended
"""

from __future__ import annotations

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.dependencies import get_current_user_id
from app.schemas.trend_matching import (
    TrendMatchExplanationOut,
    TrendMatchOut,
    TrendMatchRefreshResponse,
)
from app.services.factory import trend_matching_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/trend-matches", tags=["trend-matching"])


@router.get("", response_model=list[TrendMatchOut])
async def get_trend_matches(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> list[TrendMatchOut]:
    """Return personalized ranked trend opportunities for the current creator.

    Returns an empty list (not an error) if no matches exist yet.
    The caller should trigger a refresh if this returns empty.
    """
    try:
        matches = await trend_matching_service.get_matches(
            user_id=user_id, limit=limit
        )
        logger.info(
            "trend_matches_fetched user=%s count=%d", user_id, len(matches)
        )
        return matches
    except Exception as exc:
        logger.error("Failed to fetch trend matches for user %s: %s", user_id, exc)
        # Graceful degradation — never crash the dashboard
        return []


@router.post("/refresh", response_model=TrendMatchRefreshResponse)
async def refresh_trend_matches(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> TrendMatchRefreshResponse:
    """Recompute trend-creator matching for the authenticated user.

    Runs the full matching pipeline: loads Creator DNA, audience persona,
    and active trends, then scores and persists matches.
    """
    try:
        result = await trend_matching_service.refresh_matches(user_id=user_id)
        logger.info(
            "trend_matching_refresh user=%s status=%s matches=%d",
            user_id,
            result.status,
            result.matches_generated,
        )
        return result
    except Exception as exc:
        logger.error("Trend matching refresh failed for user %s: %s", user_id, exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Trend matching refresh failed — please try again later",
        ) from exc


@router.get("/explanations/{match_id}", response_model=TrendMatchExplanationOut)
async def get_match_explanation(
    match_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> TrendMatchExplanationOut:
    """Explain WHY a specific trend was recommended for this creator.

    Returns a detailed breakdown of scoring factors and reasoning.
    404 if the match doesn't exist or doesn't belong to this user.
    """
    try:
        explanation = await trend_matching_service.get_explanation(
            match_id=match_id, user_id=user_id
        )
    except Exception as exc:
        logger.error(
            "Failed to get explanation for match %s user %s: %s",
            match_id, user_id, exc,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate match explanation",
        ) from exc

    if not explanation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found or does not belong to this user",
        )

    return explanation

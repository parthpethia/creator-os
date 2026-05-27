"""Strategic Opportunity Expansion API endpoints.

Sprint 7 — Phase 3: Strategic Opportunity Expansion Engine.
"""

from __future__ import annotations

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import get_current_user_id
from app.schemas.opportunity_expansion import (
    OpportunityExpansionOut,
    OpportunityExpansionExplanationOut,
    OpportunityExpansionGenerateResponse,
)
from app.services.factory import opportunity_expansion_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/opportunity-expansions", tags=["opportunity-expansions"])


@router.get("/{trend_match_id}", response_model=list[OpportunityExpansionOut])
async def get_opportunity_expansions(
    trend_match_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> list[OpportunityExpansionOut]:
    """Return all generated strategic angles for a specific trend match."""
    try:
        expansions = await opportunity_expansion_service.get_expansions(
            trend_match_id=trend_match_id, user_id=user_id
        )
        return expansions
    except Exception as exc:
        logger.error(
            "Failed to fetch expansions for match %s user %s: %s",
            trend_match_id, user_id, exc
        )
        return []


@router.post("/generate/{trend_match_id}", response_model=OpportunityExpansionGenerateResponse)
async def generate_opportunity_expansions(
    trend_match_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> OpportunityExpansionGenerateResponse:
    """Generate differentiated strategic angles for a matched trend."""
    try:
        result = await opportunity_expansion_service.generate_expansions(
            trend_match_id=trend_match_id, user_id=user_id
        )
        if result.status == "failed" and not result.expansions_generated:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=result.errors[0] if result.errors else "Failed to generate valid expansions."
            )
        return result
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(
            "Failed to generate expansions for match %s user %s: %s",
            trend_match_id, user_id, exc
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while generating opportunity expansions."
        ) from exc


@router.get("/explanations/{expansion_id}", response_model=OpportunityExpansionExplanationOut)
async def get_expansion_explanation(
    expansion_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> OpportunityExpansionExplanationOut:
    """Explain WHY a specific strategic angle is differentiated and how it fits the creator."""
    try:
        explanation = await opportunity_expansion_service.get_explanation(
            expansion_id=expansion_id, user_id=user_id
        )
    except Exception as exc:
        logger.error(
            "Failed to get explanation for expansion %s user %s: %s",
            expansion_id, user_id, exc,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate expansion explanation",
        ) from exc

    if not explanation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Expansion not found or does not belong to this user",
        )

    return explanation

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import get_current_user_id
from app.repos.supabase_client import RepositoryError
from app.schemas.comparisons import ComparisonActionRequest, ComparisonGenerateRequest, ComparisonOut, ComparativeIntelligenceStatsOut
from app.services.factory import comparisons_service

router = APIRouter(prefix="/comparisons", tags=["comparisons"])


@router.get("/intelligence", response_model=ComparativeIntelligenceStatsOut)
async def get_comparisons_intelligence(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> ComparativeIntelligenceStatsOut:
    try:
        return await comparisons_service.get_comparisons_intelligence(user_id=user_id)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to fetch comparative intelligence right now",
        ) from exc


@router.post("/generate", response_model=ComparisonOut)
async def generate_comparisons(
    payload: ComparisonGenerateRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> ComparisonOut:
    try:
        return await comparisons_service.generate_comparisons(user_id=user_id, request=payload)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to generate comparisons right now",
        ) from exc


@router.patch("/{comparison_id}/action", response_model=ComparisonOut)
async def handle_comparison_action(
    comparison_id: UUID,
    payload: ComparisonActionRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> ComparisonOut:
    try:
        return await comparisons_service.handle_action(user_id=user_id, comparison_id=comparison_id, request=payload)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to update comparison right now",
        ) from exc

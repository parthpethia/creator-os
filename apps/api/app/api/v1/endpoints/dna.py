from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import get_current_user_id
from app.repos.supabase_client import RepositoryError
from app.schemas.dna import DnaAnalyzeRequest, DnaAnalyzeResponse, DnaLatestResponse
from app.services.factory import dna_service

router = APIRouter(prefix="/dna", tags=["dna"])


@router.post("/analyze", response_model=DnaAnalyzeResponse)
async def analyze_dna(
    payload: DnaAnalyzeRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> DnaAnalyzeResponse:
    del payload
    profile, based_on_script_count = await dna_service.analyze(user_id=user_id)
    return DnaAnalyzeResponse(profile=profile, based_on_script_count=based_on_script_count)


@router.get("/latest", response_model=DnaLatestResponse)
async def latest_dna(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> DnaLatestResponse:
    try:
        profile = await dna_service.get_latest(user_id=user_id)
        return DnaLatestResponse(profile=profile)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Creator profile continuity is temporarily unavailable",
        ) from exc

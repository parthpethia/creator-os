from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import get_current_user_id
from app.repos.supabase_client import RepositoryError
from app.schemas.dna import (
    CreatorProfileOut,
    CreatorProfileUpdateRequest,
    CreatorProfileVersionOut,
    DnaAnalyzeRequest,
    DnaAnalyzeResponse,
    DnaLatestResponse,
    DnaVersionsResponse,
)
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


@router.patch("", response_model=CreatorProfileOut)
@router.patch("/", response_model=CreatorProfileOut, include_in_schema=False)
async def update_dna(
    payload: CreatorProfileUpdateRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> CreatorProfileOut:
    """Update Creator DNA parameters, custom brand rules, avoid words, and preferred vocabulary."""
    return await dna_service.update_profile(user_id=user_id, req=payload)


@router.get("/versions", response_model=DnaVersionsResponse)
async def list_dna_versions(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> DnaVersionsResponse:
    """List historical versions of Creator DNA profile for authenticated user."""
    raw_versions = await dna_service.list_versions(user_id=user_id)
    parsed = []
    for r in raw_versions:
        prof = await dna_service.get_version(user_id=user_id, version=r["profile_version"])
        if prof:
            parsed.append(
                CreatorProfileVersionOut(
                    version=r["profile_version"],
                    created_at=r.get("created_at", ""),
                    profile=prof,
                )
            )
    return DnaVersionsResponse(versions=parsed, total=len(parsed))


@router.get("/versions/{version}")
async def get_dna_version(
    version: int,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
):
    """Retrieve a specific historical version of Creator DNA profile."""
    profile = await dna_service.get_version(user_id=user_id, version=version)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"DNA version {version} not found for this user",
        )
    return {"version": version, "profile": profile}


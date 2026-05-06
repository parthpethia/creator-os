from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import get_current_user_id
from app.repos.supabase_client import RepositoryError
from app.schemas.performance import PerformanceSnapshotIn, PerformanceSnapshotOut, PerformanceIntelligenceOut
from app.services.factory import performance_engine, performance_repo

router = APIRouter(prefix="/performance", tags=["performance"])


@router.post("/snapshots", response_model=PerformanceSnapshotOut)
async def create_snapshot(
    snapshot: PerformanceSnapshotIn,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> PerformanceSnapshotOut:
    try:
        return await performance_repo.create(user_id=user_id, snapshot=snapshot)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to save performance snapshot right now",
        ) from exc


@router.get("/snapshots", response_model=list[PerformanceSnapshotOut])
async def list_snapshots(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> list[PerformanceSnapshotOut]:
    try:
        return await performance_repo.list_by_user(user_id=user_id)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to list performance snapshots right now",
        ) from exc


@router.get("/intelligence", response_model=PerformanceIntelligenceOut)
async def get_intelligence(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> PerformanceIntelligenceOut:
    try:
        return await performance_engine.analyze(user_id=user_id)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to load performance intelligence right now",
        ) from exc

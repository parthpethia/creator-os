from uuid import UUID

from fastapi import APIRouter

from app.schemas.performance import PerformanceSnapshotIn, PerformanceSnapshotOut, PerformanceIntelligenceOut
from app.services.factory import performance_engine, performance_repo

router = APIRouter(prefix="/performance", tags=["performance"])


@router.post("/snapshots", response_model=PerformanceSnapshotOut)
async def create_snapshot(snapshot: PerformanceSnapshotIn) -> PerformanceSnapshotOut:
    # MVP: hardcoded user
    user_id = UUID("00000000-0000-0000-0000-000000000001")
    return await performance_repo.create(user_id=user_id, snapshot=snapshot)


@router.get("/snapshots", response_model=list[PerformanceSnapshotOut])
async def list_snapshots() -> list[PerformanceSnapshotOut]:
    user_id = UUID("00000000-0000-0000-0000-000000000001")
    return await performance_repo.list_by_user(user_id=user_id)


@router.get("/intelligence", response_model=PerformanceIntelligenceOut)
async def get_intelligence() -> PerformanceIntelligenceOut:
    user_id = UUID("00000000-0000-0000-0000-000000000001")
    return await performance_engine.analyze(user_id=user_id)

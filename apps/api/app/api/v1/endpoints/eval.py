"""FastAPI endpoints for querying AI evaluation baselines and benchmark historical scores."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import get_current_user_id
from app.services.eval_harness import EvalHarness

router = APIRouter()
eval_harness = EvalHarness()


@router.get("/baselines/{dataset_name}")
async def get_eval_baseline(
    dataset_name: str,
    user_id: UUID = Depends(get_current_user_id),
) -> dict[str, Any]:
    """Get the latest numeric benchmark score and baseline metrics for a given dataset."""
    baseline = await eval_harness.get_latest_baseline(dataset_name)
    if not baseline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No baseline scores found for dataset '{dataset_name}'",
        )
    return {"status": "success", "baseline": baseline}


@router.get("/baselines")
async def list_eval_baselines(
    user_id: UUID = Depends(get_current_user_id),
) -> dict[str, Any]:
    """List historical evaluation benchmark scores and prompt baseline records."""
    results = await eval_harness.eval_repo.list_results(limit=50)
    return {"status": "success", "baselines": results}

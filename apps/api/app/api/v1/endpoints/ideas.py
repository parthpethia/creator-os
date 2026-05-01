from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import get_current_user_id
from app.repos.supabase_client import RepositoryError
from app.schemas.ideas import IdeasGenerateRequest, IdeasGenerateResponse
from app.services.factory import ideas_service

router = APIRouter(prefix="/ideas", tags=["ideas"])


@router.post("/generate", response_model=IdeasGenerateResponse)
async def generate_ideas(
    payload: IdeasGenerateRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> IdeasGenerateResponse:
    ideas, best_next_move = await ideas_service.generate(
        user_id=user_id,
        count=payload.count,
        goal=payload.goal,
        platform=payload.platform,
        niche=payload.niche,
        content_style=payload.content_style,
    )
    return IdeasGenerateResponse(ideas=ideas, best_next_move=best_next_move)


@router.get("/latest", response_model=IdeasGenerateResponse)
async def latest_ideas(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> IdeasGenerateResponse:
    try:
        ideas, best_next_move = await ideas_service.get_latest(user_id=user_id)
        return IdeasGenerateResponse(ideas=ideas, best_next_move=best_next_move)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Idea continuity is temporarily unavailable",
        ) from exc

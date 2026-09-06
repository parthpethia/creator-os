from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import get_current_user_id
from app.repos.supabase_client import RepositoryError
from app.schemas.ideas import (
    CustomIdeaRequest,
    IdeaOut,
    IdeaSaveRequest,
    IdeasGenerateRequest,
    IdeasGenerateResponse,
)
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


@router.patch("/{idea_id}/save", response_model=IdeaOut)
async def toggle_save_idea(
    idea_id: UUID,
    payload: IdeaSaveRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> IdeaOut:
    """Save or unsave an idea."""
    return await ideas_service.toggle_save(user_id=user_id, idea_id=idea_id, is_saved=payload.is_saved)


@router.post("/custom", response_model=IdeaOut)
async def create_custom_idea(
    payload: CustomIdeaRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> IdeaOut:
    """Add a custom creator topic and enrich it with Creator DNA."""
    return await ideas_service.create_custom_idea(user_id=user_id, req=payload)


@router.post("/{idea_id}/regenerate-similar", response_model=IdeaOut)
async def regenerate_similar_idea(
    idea_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> IdeaOut:
    """Generate a fresh strategic angle on an existing idea."""
    return await ideas_service.regenerate_similar(user_id=user_id, idea_id=idea_id)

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


# --- Idea Intelligence & Feedback Endpoints ---

from app.schemas.creator_intelligence import IdeaFeedbackRequest, IdeaFeedbackOut
from app.services.factory import idea_feedback_repo, attribution_service


@router.post("/{idea_id}/feedback", response_model=IdeaFeedbackOut)
async def record_idea_feedback(
    idea_id: str,
    payload: IdeaFeedbackRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> IdeaFeedbackOut:
    """Record creator feedback (SAVE, REJECT, NOT_MY_STYLE, MORE_LIKE_THIS, etc.) to train future recommendations."""
    record = await idea_feedback_repo.record_feedback(
        user_id=user_id,
        idea_id=idea_id,
        action=payload.action,
        notes=payload.notes,
    )
    return IdeaFeedbackOut(
        id=record["id"],
        user_id=user_id,
        idea_id=record["idea_id"],
        action=record["action"],
        notes=record.get("notes"),
        created_at=record["created_at"],
    )


@router.get("/{idea_id}/evidence")
async def get_idea_evidence(
    idea_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
):
    """Retrieve supporting evidence and performance metrics behind an idea recommendation."""
    chain = await attribution_service.get_attribution_chain(user_id=user_id, idea_id=idea_id)
    idea = chain.get("idea")
    if not idea:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Idea {idea_id} not found",
        )
    return {
        "idea_id": idea_id,
        "topic_title": idea.get("topic_title"),
        "why_this_creator": idea.get("why_this_creator"),
        "why_now": idea.get("why_now"),
        "supporting_evidence": idea.get("supporting_evidence", []),
        "evidence_strength": idea.get("evidence_strength", 1.0),
        "creator_fit_score": idea.get("creator_fit_score", 85),
    }


@router.get("/{idea_id}/attribution")
async def get_idea_attribution(
    idea_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
):
    """Retrieve full traceable attribution chain: Idea -> Script -> Social Content -> Performance Snapshots."""
    return await attribution_service.get_attribution_chain(user_id=user_id, idea_id=idea_id)


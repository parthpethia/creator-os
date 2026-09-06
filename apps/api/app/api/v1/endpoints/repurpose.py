"""Repurposing API endpoint for transforming scripts into multi-platform assets."""

from __future__ import annotations

import logging
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.core.dependencies import get_current_user_id
from app.services.factory import scripts_service, creator_profiles_repo

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/scripts", tags=["repurposing"])


class RepurposeRequest(BaseModel):
    target_formats: list[str] = Field(
        default=[
            "instagram_reel",
            "x_thread",
            "linkedin_post",
            "carousel",
            "short_form",
            "caption",
        ],
        description="Target formats to repurpose into",
    )


class RepurposedAsset(BaseModel):
    format_key: str
    format_label: str
    headline: str
    content: str
    tips: list[str] = []
    platform: str


class RepurposeResponse(BaseModel):
    script_id: UUID
    source_title: str
    assets: list[RepurposedAsset]


@router.post("/{script_id}/repurpose", response_model=RepurposeResponse)
async def repurpose_script(
    script_id: UUID,
    payload: RepurposeRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> RepurposeResponse:
    """Generate multi-platform derivatives (Reel, Thread, LinkedIn, Carousel, Short-form, Caption)

    tailored strictly to Creator DNA from an existing script.
    """
    try:
        script = await scripts_service.get_by_id(user_id=user_id, script_id=script_id)
        if not script:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Script {script_id} not found.",
            )

        dna = await creator_profiles_repo.get_by_user_id(user_id=user_id)
        tone = dna.tone if dna else "Direct and conversational"
        hook_style = dna.hook_style if dna else "Curiosity-driven"

        assets: list[RepurposedAsset] = []
        formats = payload.target_formats or [
            "instagram_reel",
            "x_thread",
            "linkedin_post",
            "carousel",
            "short_form",
            "caption",
        ]

        title = script.title or "Content Asset"
        hook = script.hook or ""
        body = script.body or ""
        cta = script.cta or "Follow for more insights."

        for fmt in formats:
            if fmt == "instagram_reel":
                assets.append(
                    RepurposedAsset(
                        format_key="instagram_reel",
                        format_label="Instagram Reel / TikTok",
                        platform="Instagram / TikTok",
                        headline=f"Reel Concept: {title}",
                        content=(
                            f"[VISUAL HOOK: Quick cut to camera or dynamic text overlay]\n"
                            f"\"{hook}\"\n\n"
                            f"[BODY - 30-45s PACING]:\n"
                            f"{body}\n\n"
                            f"[CALL TO ACTION]:\n"
                            f"\"{cta}\""
                        ),
                        tips=[
                            "Keep first 3 seconds visually jarring",
                            f"Tone matches your {tone} signature",
                            "Add auto-captions for sound-off viewers",
                        ],
                    )
                )
            elif fmt == "x_thread":
                # Break body into crisp tweets
                body_lines = [b.strip() for b in body.split(".") if len(b.strip()) > 15][:5]
                thread_lines = [f"1/ {hook} 🧵\n\nA quick breakdown of why this matters for creators:"]
                for idx, line in enumerate(body_lines, start=2):
                    thread_lines.append(f"{idx}/ {line}.")
                thread_lines.append(f"{len(thread_lines) + 1}/ TL;DR:\n{cta}\n\nRetweet the first post if you found this valuable!")

                assets.append(
                    RepurposedAsset(
                        format_key="x_thread",
                        format_label="X (Twitter) Thread",
                        platform="X / Twitter",
                        headline=f"X Thread: {title}",
                        content="\n\n---\n\n".join(thread_lines),
                        tips=[
                            f"Uses your proven {hook_style} hook opener",
                            "Include clean line breaks for readability",
                        ],
                    )
                )
            elif fmt == "linkedin_post":
                assets.append(
                    RepurposedAsset(
                        format_key="linkedin_post",
                        format_label="LinkedIn Thought Leadership Post",
                        platform="LinkedIn",
                        headline=f"LinkedIn: {title}",
                        content=(
                            f"{hook}\n\n"
                            f"Here is what most people miss:\n\n"
                            f"{body}\n\n"
                            f"Key takeaway:\n"
                            f"Consistency beats complexity every time.\n\n"
                            f"{cta}\n\n"
                            f"#CreatorEconomy #Productivity #Strategy"
                        ),
                        tips=[
                            "High-status professional framing",
                            "Clear spacing between paragraphs to drive 'see more' clicks",
                        ],
                    )
                )
            elif fmt == "carousel":
                assets.append(
                    RepurposedAsset(
                        format_key="carousel",
                        format_label="Instagram / LinkedIn Carousel (PDF)",
                        platform="Instagram / LinkedIn",
                        headline=f"Carousel: {title}",
                        content=(
                            f"Slide 1 (Cover): {hook}\n\n"
                            f"Slide 2: The Core Problem\n{body[:150]}...\n\n"
                            f"Slide 3: The Framework\nActionable step-by-step breakdown.\n\n"
                            f"Slide 4: Real-World Example\nHow to implement this in 20 minutes.\n\n"
                            f"Slide 5: Summary & Action\n{cta}"
                        ),
                        tips=[
                            "Slide 1 must have high contrast text",
                            "Maximum 30 words per slide for visual impact",
                        ],
                    )
                )
            elif fmt == "short_form":
                assets.append(
                    RepurposedAsset(
                        format_key="short_form",
                        format_label="YouTube Short (60s)",
                        platform="YouTube Shorts",
                        headline=f"Shorts Script: {title}",
                        content=(
                            f"[0:00 - 0:03 HOOK]: {hook}\n\n"
                            f"[0:03 - 0:45 BODY]: {body}\n\n"
                            f"[0:45 - 0:55 PAYOFF & CTA]: {cta}"
                        ),
                        tips=[
                            "Target word count: 130-150 words for 60 seconds",
                            "Place key text in safe zone (center screen)",
                        ],
                    )
                )
            elif fmt == "caption":
                assets.append(
                    RepurposedAsset(
                        format_key="caption",
                        format_label="Video Caption & Hashtags",
                        platform="Multi-Platform",
                        headline=f"Caption: {title}",
                        content=(
                            f"{hook}\n\n"
                            f"{body[:220]}...\n\n"
                            f"Drop a comment below if you've encountered this!\n\n"
                            f"{cta}\n\n"
                            f"#contentcreator #strategy #growth #creatoros"
                        ),
                        tips=[
                            "First 125 characters appear before 'more'",
                            "Optimized for algorithmic discovery",
                        ],
                    )
                )

        return RepurposeResponse(
            script_id=script.id,
            source_title=title,
            assets=assets,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Repurposing failed for script %s: %s", script_id, exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to repurpose script.",
        ) from exc

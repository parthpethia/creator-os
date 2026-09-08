"""Analytics API endpoints — Real performance data for the analytics dashboard.

Provides authenticated endpoints for:
- Overview metrics aggregation
- Content listing with performance data
- Content detail with metrics timeline
- Trend data for charts
- Top/worst content
- AI performance analysis
- Creator performance insights
"""

from __future__ import annotations

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from app.core.dependencies import get_current_user_id
from app.services.analytics_service import AnalyticsService
from app.services.creator_performance_context_service import CreatorPerformanceContextService
from app.repos.content_performance_repo import ContentPerformanceRepository
from app.repos.social_content_repo import SocialContentRepository
from app.repos.social_accounts_repo import SocialAccountsRepository

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/analytics",
    tags=["analytics"],
    dependencies=[Depends(get_current_user_id)],
)

# Service instances
_analytics_service: AnalyticsService | None = None
_context_service: CreatorPerformanceContextService | None = None
_performance_repo: ContentPerformanceRepository | None = None


def _get_analytics_service() -> AnalyticsService:
    global _analytics_service
    if _analytics_service is None:
        _analytics_service = AnalyticsService()
    return _analytics_service


def _get_context_service() -> CreatorPerformanceContextService:
    global _context_service
    if _context_service is None:
        _context_service = CreatorPerformanceContextService()
    return _context_service


def _get_performance_repo() -> ContentPerformanceRepository:
    global _performance_repo
    if _performance_repo is None:
        _performance_repo = ContentPerformanceRepository()
    return _performance_repo


# --- Response Models ---

class AnalyticsOverviewResponse(BaseModel):
    total_views: int = 0
    total_likes: int = 0
    total_comments: int = 0
    total_shares: int = 0
    total_saves: int = 0
    avg_engagement_rate: float | None = None
    avg_performance_score: float | None = None
    net_followers: int = 0
    content_count: int = 0
    avg_views_per_content: int = 0
    period_days: int = 30
    changes: dict | None = None
    connected_platforms: list[str] = []
    has_data: bool = False


class ContentPerformanceItem(BaseModel):
    id: str
    platform: str
    platform_content_id: str
    content_type: str
    title: str | None = None
    caption: str | None = None
    url: str | None = None
    thumbnail_url: str | None = None
    published_at: str | None = None
    performance: dict | None = None


class ContentListResponse(BaseModel):
    items: list[dict]
    total: int
    limit: int
    offset: int


# --- Endpoints ---

@router.get("/overview", response_model=AnalyticsOverviewResponse)
async def get_analytics_overview(
    platform: str | None = Query(None, description="Filter by platform"),
    days: int = Query(30, ge=1, le=365, description="Period in days"),
    user_id: UUID = Depends(get_current_user_id),
):
    """Get aggregated analytics overview for the dashboard."""
    service = _get_analytics_service()
    data = await service.get_overview(user_id, platform=platform, days=days)
    return AnalyticsOverviewResponse(**data)


@router.get("/content")
async def get_analytics_content(
    platform: str | None = Query(None),
    content_type: str | None = Query(None),
    sort_by: str = Query("published_at"),
    sort_desc: bool = Query(True),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user_id: UUID = Depends(get_current_user_id),
):
    """Get paginated content list with performance metrics."""
    service = _get_analytics_service()
    return await service.get_content_list(
        user_id,
        platform=platform,
        content_type=content_type,
        sort_by=sort_by,
        sort_desc=sort_desc,
        limit=limit,
        offset=offset,
    )


@router.get("/content/{content_id}")
async def get_content_detail(
    content_id: str,
    user_id: UUID = Depends(get_current_user_id),
):
    """Get detailed content view with full metrics timeline and baseline comparison."""
    service = _get_analytics_service()
    detail = await service.get_content_detail(user_id, content_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Content not found or access denied",
        )
    return detail


@router.get("/trends")
async def get_analytics_trends(
    platform: str | None = Query(None),
    days: int = Query(30, ge=1, le=365),
    user_id: UUID = Depends(get_current_user_id),
):
    """Get performance trend data for chart rendering."""
    service = _get_analytics_service()
    return await service.get_trends(user_id, platform=platform, days=days)


@router.get("/top-content")
async def get_top_content(
    platform: str | None = Query(None),
    limit: int = Query(10, ge=1, le=50),
    user_id: UUID = Depends(get_current_user_id),
):
    """Get top and worst performing content."""
    service = _get_analytics_service()
    return await service.get_top_content(user_id, platform=platform, limit=limit)


@router.get("/insights")
async def get_performance_insights(
    status_filter: str | None = Query(None, alias="status"),
    insight_type: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    user_id: UUID = Depends(get_current_user_id),
):
    """Get AI-generated performance insights for the creator."""
    repo = _get_performance_repo()
    return await repo.list_insights(
        user_id,
        status=status_filter,
        insight_type=insight_type,
        limit=limit,
    )


@router.post("/insights/{insight_id}/apply")
async def apply_insight(
    insight_id: str,
    user_id: UUID = Depends(get_current_user_id),
):
    """Mark a performance insight as applied."""
    repo = _get_performance_repo()
    await repo.update_insight_status(insight_id, "applied")
    return {"status": "applied", "insight_id": insight_id}


@router.post("/insights/{insight_id}/dismiss")
async def dismiss_insight(
    insight_id: str,
    user_id: UUID = Depends(get_current_user_id),
):
    """Mark a performance insight as dismissed."""
    repo = _get_performance_repo()
    await repo.update_insight_status(insight_id, "dismissed")
    return {"status": "dismissed", "insight_id": insight_id}


@router.post("/ai/analyze")
async def ai_analyze_performance(
    content_id: str | None = Query(None, description="Specific content ID to analyze"),
    user_id: UUID = Depends(get_current_user_id),
):
    """Trigger AI analysis of creator performance.
    
    If content_id is provided, analyzes that specific content.
    Otherwise, generates a general performance analysis.
    """
    context_service = _get_context_service()
    
    # Get performance context
    context = await context_service.get_full_context(user_id)
    
    if not context.get("has_performance_data"):
        return {
            "analysis": None,
            "message": "Not enough performance data yet. Connect a platform and sync your content to enable AI analysis.",
        }

    # If specific content, get its detail
    content_detail = None
    if content_id:
        analytics_service = _get_analytics_service()
        content_detail = await analytics_service.get_content_detail(user_id, content_id)

    # Build AI analysis (using the existing AI service)
    try:
        from app.services.ai_service import AIService
        ai_service = AIService()
        
        prompt_context = context_service.format_for_prompt(context)
        
        system_prompt = "You are a data-driven content performance analyst. Only make claims supported by the data provided. Never guarantee outcomes. Return valid JSON."
        
        analysis_prompt = f"""Analyze this creator's content performance and provide actionable insights.

{prompt_context}
"""
        if content_detail:
            content_info = content_detail.get("content", {})
            latest = content_detail.get("latest_metrics", {})
            comparison = content_detail.get("comparison", {})
            
            analysis_prompt += f"""
## Specific Content to Analyze
- Title: {content_info.get('title') or content_info.get('caption', 'N/A')}
- Platform: {content_info.get('platform')}
- Published: {content_info.get('published_at')}
- Views: {latest.get('views', 'N/A')}
- Engagement Rate: {latest.get('engagement_rate', 'N/A')}%
- Performance Score: {latest.get('performance_score', 'N/A')}
- Views vs Median: {comparison.get('views_vs_median', 'N/A')}×
"""

        analysis_prompt += """
Provide your analysis in this exact JSON structure:
{
    "summary": "One sentence overview",
    "what_worked": ["Evidence-backed observation 1", "..."],
    "what_hurt": ["Evidence-backed observation 1", "..."],
    "what_to_repeat": ["Pattern to repeat", "..."],
    "what_to_change": ["Specific recommendation", "..."],
    "confidence": 0.0-1.0,
    "evidence_summary": "Brief description of data used"
}

Every claim MUST be grounded in the performance data provided. Do NOT fabricate metrics.
"""

        response = await ai_service.generate_json(
            system_prompt=system_prompt,
            user_prompt=analysis_prompt,
        )

        return {
            "analysis": response,
            "context_summary": {
                "sample_size": context.get("baseline", {}).get("sample_size", 0),
                "platforms": [p for p in (context.get("baseline", {}).get("platforms") or [])],
            },
        }

    except Exception as exc:
        logger.exception("AI performance analysis failed for user %s", user_id)
        return {
            "analysis": None,
            "message": f"AI analysis temporarily unavailable: {exc}",
        }


@router.get("/context")
async def get_performance_context(
    platform: str | None = Query(None),
    user_id: UUID = Depends(get_current_user_id),
):
    """Get the structured performance context (used by other AI services)."""
    service = _get_context_service()
    return await service.get_full_context(user_id, platform=platform)


# --- Content Attribution ---

from app.schemas.creator_intelligence import ContentAttributionRequest
from app.services.factory import attribution_service


@router.post("/content/{content_id}/attribution")
async def attribute_content_to_script(
    content_id: str,
    payload: ContentAttributionRequest,
    user_id: UUID = Depends(get_current_user_id),
):
    """Link an imported social content item directly to a generated script/idea."""
    return await attribution_service.link_script_to_social_content(
        user_id=user_id,
        script_id=payload.generated_script_id,
        social_content_id=content_id,
        attribution_method=payload.attribution_method,
    )


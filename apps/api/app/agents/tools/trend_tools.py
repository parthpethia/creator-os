"""Sprint 9: Trend production tools.

These tools are deterministic, structured, and safe to invoke from any agent.
They simulate real backend calls when external trend data is unavailable but
expose stable, typed outputs that downstream agents can consume.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from app.agents.base.tools import ToolSpec


async def _trend_search(params: dict[str, Any], _context: dict[str, Any] | None) -> dict[str, Any]:
    niche = (params.get("niche") or "general").lower()
    platform = (params.get("platform") or "tiktok").lower()
    limit = int(params.get("limit", 10))

    catalog = [
        {
            "id": "ai_productivity",
            "name": "AI-powered productivity hacks",
            "categories": ["technology", "productivity", "general"],
            "platforms": {"tiktok": 0.92, "shorts": 0.85, "reels": 0.8, "long_form": 0.6},
            "momentum": 0.92,
            "virality": 0.88,
            "stage": "growth",
            "estimated_peak_days": 14,
        },
        {
            "id": "micro_learning",
            "name": "Micro-learning content formats",
            "categories": ["education", "creator", "general"],
            "platforms": {"tiktok": 0.85, "shorts": 0.9, "reels": 0.75, "long_form": 0.55},
            "momentum": 0.78,
            "virality": 0.72,
            "stage": "peak",
            "estimated_peak_days": 7,
        },
        {
            "id": "authentic_storytelling",
            "name": "Authentic storytelling over polished content",
            "categories": ["creator", "lifestyle", "general"],
            "platforms": {"tiktok": 0.8, "shorts": 0.7, "reels": 0.85, "long_form": 0.7},
            "momentum": 0.85,
            "virality": 0.65,
            "stage": "growth",
            "estimated_peak_days": 21,
        },
        {
            "id": "hook_first",
            "name": "Hook-first video structure",
            "categories": ["creator", "marketing", "general"],
            "platforms": {"tiktok": 0.95, "shorts": 0.92, "reels": 0.88, "long_form": 0.7},
            "momentum": 0.7,
            "virality": 0.82,
            "stage": "mature",
            "estimated_peak_days": 3,
        },
        {
            "id": "niche_authority",
            "name": "Niche authority positioning",
            "categories": ["creator", "business", "general"],
            "platforms": {"tiktok": 0.7, "shorts": 0.6, "reels": 0.7, "long_form": 0.85},
            "momentum": 0.65,
            "virality": 0.55,
            "stage": "evergreen",
            "estimated_peak_days": 90,
        },
        {
            "id": "ugc_repurposing",
            "name": "UGC repurposing across platforms",
            "categories": ["creator", "marketing", "ecommerce"],
            "platforms": {"tiktok": 0.78, "shorts": 0.7, "reels": 0.82, "long_form": 0.5},
            "momentum": 0.74,
            "virality": 0.69,
            "stage": "growth",
            "estimated_peak_days": 28,
        },
    ]

    relevant = [
        t for t in catalog if niche in t["categories"] or "general" in t["categories"]
    ]

    for t in relevant:
        t["platform_score"] = t["platforms"].get(platform, 0.5)

    relevant.sort(
        key=lambda t: 0.4 * t["momentum"] + 0.3 * t["virality"] + 0.3 * t["platform_score"],
        reverse=True,
    )

    return {
        "trends": relevant[:limit],
        "platform": platform,
        "niche": niche,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "source": "trend_catalog_v1",
    }


async def _trend_score(params: dict[str, Any], _context: dict[str, Any] | None) -> dict[str, Any]:
    trend = params.get("trend") or {}
    weights = params.get("weights") or {"momentum": 0.3, "virality": 0.25, "fit": 0.3, "platform": 0.15}

    momentum = float(trend.get("momentum", trend.get("momentum_score", 0.5)))
    virality = float(trend.get("virality", trend.get("virality_score", 0.5)))
    fit = float(params.get("creator_fit", trend.get("creator_fit_score", 0.5)))
    platform_score = float(trend.get("platform_score", 0.5))

    composite = (
        weights["momentum"] * momentum
        + weights["virality"] * virality
        + weights["fit"] * fit
        + weights["platform"] * platform_score
    )

    return {
        "composite_score": round(composite, 4),
        "components": {
            "momentum": momentum,
            "virality": virality,
            "fit": fit,
            "platform_relevance": platform_score,
        },
        "weights": weights,
        "verdict": "high" if composite >= 0.75 else "medium" if composite >= 0.55 else "low",
    }


async def _creator_fit_analysis(
    params: dict[str, Any], _context: dict[str, Any] | None
) -> dict[str, Any]:
    creator_profile = params.get("creator_profile") or {}
    trend = params.get("trend") or {}

    creator_topics = {t.lower() for t in creator_profile.get("topics", [])}
    trend_categories = {c.lower() for c in trend.get("categories", [])}
    overlap = creator_topics.intersection(trend_categories)

    voice_alignment = float(creator_profile.get("voice_alignment", 0.6))
    audience_alignment = float(creator_profile.get("audience_alignment", 0.55))

    topic_fit = 0.4 + 0.6 * (len(overlap) / max(1, len(trend_categories)))
    overall = 0.4 * topic_fit + 0.3 * voice_alignment + 0.3 * audience_alignment

    return {
        "overall_fit": round(overall, 4),
        "topic_fit": round(topic_fit, 4),
        "voice_alignment": voice_alignment,
        "audience_alignment": audience_alignment,
        "overlapping_topics": sorted(overlap),
        "verdict": "strong" if overall >= 0.75 else "moderate" if overall >= 0.55 else "weak",
    }


async def _trend_decay_detection(
    params: dict[str, Any], _context: dict[str, Any] | None
) -> dict[str, Any]:
    trend = params.get("trend") or {}
    momentum = float(trend.get("momentum", 0.5))
    stage = trend.get("stage", "growth")
    estimated_peak_days = float(trend.get("estimated_peak_days", 14))

    half_life_days = max(2.0, estimated_peak_days * 0.5)
    decay_rate = math.log(2) / half_life_days

    days_to_threshold = math.log(max(momentum, 0.01) / 0.3) / decay_rate if momentum > 0.3 else 0

    decaying = stage in ("mature", "declining") or momentum < 0.45
    return {
        "is_decaying": decaying,
        "momentum": momentum,
        "stage": stage,
        "decay_rate_per_day": round(decay_rate, 4),
        "days_until_below_threshold": round(max(days_to_threshold, 0), 2),
        "recommendation": "skip" if decaying else "act_now" if days_to_threshold < 7 else "monitor",
    }


async def _opportunity_expansion(
    params: dict[str, Any], _context: dict[str, Any] | None
) -> dict[str, Any]:
    seed = params.get("seed_trend") or {}
    name = seed.get("name", "trend")
    angles_template = seed.get("content_angles") or [
        "Tutorial",
        "Behind-the-scenes",
        "Hot take",
        "Framework share",
        "Case study",
    ]

    expansions = []
    for angle in angles_template[:5]:
        expansions.append(
            {
                "angle": angle,
                "hypothesis": f"{angle} on '{name}' will resonate with audience seeking quick value",
                "format_suggestion": "short_form" if angle in {"Hot take", "Quick tip"} else "either",
                "expected_lift": 0.65 if angle in {"Tutorial", "Framework share"} else 0.5,
            }
        )

    return {
        "trend": name,
        "expansions": expansions,
        "count": len(expansions),
    }


def register_trend_tools(registry) -> None:
    registry.register(
        ToolSpec(
            name="trend_search",
            description="Search trend catalog by niche and platform, return ranked trends.",
            schema={"niche": "str", "platform": "str", "limit": "int"},
            permissions=["all"],
            timeout_seconds=10,
            max_retries=2,
            cost_estimate=0.0,
        ),
        _trend_search,
    )
    registry.register(
        ToolSpec(
            name="trend_score",
            description="Compute composite score for a trend using configurable weights.",
            schema={"trend": "dict", "creator_fit": "float", "weights": "dict"},
            permissions=["all"],
            timeout_seconds=5,
            max_retries=1,
        ),
        _trend_score,
    )
    registry.register(
        ToolSpec(
            name="creator_fit_analysis",
            description="Score how well a trend aligns with a creator profile.",
            schema={"creator_profile": "dict", "trend": "dict"},
            permissions=["all"],
            timeout_seconds=5,
            max_retries=1,
        ),
        _creator_fit_analysis,
    )
    registry.register(
        ToolSpec(
            name="trend_decay_detection",
            description="Detect whether a trend is decaying and recommend action.",
            schema={"trend": "dict"},
            permissions=["all"],
            timeout_seconds=5,
            max_retries=1,
        ),
        _trend_decay_detection,
    )
    registry.register(
        ToolSpec(
            name="opportunity_expansion",
            description="Expand a trend into multiple content angles and hypotheses.",
            schema={"seed_trend": "dict"},
            permissions=["all"],
            timeout_seconds=5,
            max_retries=1,
        ),
        _opportunity_expansion,
    )

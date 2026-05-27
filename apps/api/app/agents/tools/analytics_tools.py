"""Sprint 9: Analytics production tools.

Deterministic scoring routines used by reviewer/evaluator agents and the
revision loop. They operate purely on the structured outputs the workflow
generates so they remain reliable in offline / mock model environments.
"""
from __future__ import annotations

from typing import Any

from app.agents.base.tools import ToolSpec


def _flatten_text(obj: Any, depth: int = 4) -> str:
    if depth == 0:
        return ""
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        return " ".join(_flatten_text(v, depth - 1) for v in obj.values())
    if isinstance(obj, (list, tuple)):
        return " ".join(_flatten_text(v, depth - 1) for v in obj)
    return ""


async def _engagement_prediction(
    params: dict[str, Any], _context: dict[str, Any] | None
) -> dict[str, Any]:
    content = params.get("content") or {}
    inner = content.get("script", content)
    metadata = content.get("metadata", {})

    hook_strength = float(metadata.get("hook_strength", 0.6))
    retention = float(metadata.get("estimated_retention_score", 0.6))
    has_cta = bool(isinstance(inner, dict) and inner.get("cta"))

    base = 0.4 + 0.3 * hook_strength + 0.25 * retention + (0.05 if has_cta else 0)
    base = min(0.97, base)

    return {
        "engagement_score": round(base, 4),
        "components": {
            "hook_strength": hook_strength,
            "retention": retention,
            "cta_present": has_cta,
        },
        "verdict": "high" if base >= 0.75 else "medium" if base >= 0.55 else "low",
    }


async def _virality_score(
    params: dict[str, Any], _context: dict[str, Any] | None
) -> dict[str, Any]:
    content = params.get("content") or {}
    trend = params.get("trend") or {}
    text = _flatten_text(content)
    text_lower = text.lower()

    virality_keywords = ["secret", "wrong", "nobody", "stop", "never", "viral", "shocked"]
    keyword_hits = sum(1 for kw in virality_keywords if kw in text_lower)
    keyword_score = min(0.3, keyword_hits * 0.07)

    trend_momentum = float(trend.get("momentum", trend.get("momentum_score", 0.5)))
    metadata = content.get("metadata", {})
    hook_strength = float(metadata.get("hook_strength", 0.6))

    score = 0.35 + keyword_score + 0.3 * hook_strength + 0.2 * trend_momentum
    score = min(0.97, score)

    return {
        "virality_score": round(score, 4),
        "components": {
            "hook_strength": hook_strength,
            "trend_momentum": trend_momentum,
            "viral_keyword_hits": keyword_hits,
        },
        "verdict": "high" if score >= 0.75 else "medium" if score >= 0.55 else "low",
    }


async def _audience_alignment(
    params: dict[str, Any], _context: dict[str, Any] | None
) -> dict[str, Any]:
    content = params.get("content") or {}
    audience = params.get("audience_profile") or {}
    text = _flatten_text(content).lower()

    interests = [i.lower() for i in audience.get("interests", [])]
    pain_points = [p.lower() for p in audience.get("pain_points", [])]

    matches_interests = sum(1 for kw in interests if kw and kw in text)
    matches_pains = sum(1 for kw in pain_points if kw and kw in text)

    interest_score = min(1.0, matches_interests / max(1, len(interests))) if interests else 0.6
    pain_score = min(1.0, matches_pains / max(1, len(pain_points))) if pain_points else 0.55

    overall = 0.6 * interest_score + 0.4 * pain_score
    return {
        "alignment_score": round(overall, 4),
        "interest_score": round(interest_score, 4),
        "pain_score": round(pain_score, 4),
        "matched_interests": matches_interests,
        "matched_pain_points": matches_pains,
    }


def register_analytics_tools(registry) -> None:
    registry.register(
        ToolSpec(
            name="engagement_prediction",
            description="Predict engagement potential for a script-shaped content payload.",
            schema={"content": "dict"},
            permissions=["all"],
            timeout_seconds=5,
            max_retries=1,
        ),
        _engagement_prediction,
    )
    registry.register(
        ToolSpec(
            name="virality_score",
            description="Estimate virality potential based on copy signals and trend momentum.",
            schema={"content": "dict", "trend": "dict"},
            permissions=["all"],
            timeout_seconds=5,
            max_retries=1,
        ),
        _virality_score,
    )
    registry.register(
        ToolSpec(
            name="audience_alignment",
            description="Score how aligned content is with the audience interests and pain points.",
            schema={"content": "dict", "audience_profile": "dict"},
            permissions=["all"],
            timeout_seconds=5,
            max_retries=1,
        ),
        _audience_alignment,
    )

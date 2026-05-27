"""Sprint 9: Autonomous Review Loop.

The Reviewer drives revisions until quality crosses a threshold, max revisions
are exhausted, or the workflow escalates. Decisions are returned as a structured
`ReviewDecision` enum.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ReviewDecision(str, Enum):
    APPROVED = "APPROVED"
    REVISE = "REVISE"
    REJECT = "REJECT"
    ESCALATE = "ESCALATE"


@dataclass
class ReviewVerdict:
    decision: ReviewDecision
    overall_score: float
    suggestions: list[str] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)
    confidence: float = 0.0
    reasoning: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "decision": self.decision.value,
            "overall_score": round(self.overall_score, 4),
            "suggestions": self.suggestions,
            "issues": self.issues,
            "confidence": round(self.confidence, 4),
            "reasoning": self.reasoning,
            "metadata": self.metadata,
        }


@dataclass
class ReviewThresholds:
    approve_min: float = 0.80
    revise_min: float = 0.55
    reject_below: float = 0.35
    max_revisions: int = 3
    confidence_floor: float = 0.5


def synthesize_review_verdict(
    review_output: dict[str, Any],
    *,
    revision_count: int,
    thresholds: ReviewThresholds | None = None,
) -> ReviewVerdict:
    """Convert reviewer agent output + revision count into a ReviewVerdict."""
    thresholds = thresholds or ReviewThresholds()
    overall = float(review_output.get("overall_score", 0.0))
    suggestions = [
        s.get("message", "") if isinstance(s, dict) else str(s)
        for s in review_output.get("suggestions", [])
    ]
    issues = [
        s for s in suggestions
        if any(tag in s.lower() for tag in ("critical", "missing", "must", "needs"))
    ]
    confidence = float(review_output.get("confidence", 0.0)) or _confidence_from_scores(review_output)

    if revision_count >= thresholds.max_revisions and overall < thresholds.approve_min:
        return ReviewVerdict(
            decision=ReviewDecision.ESCALATE,
            overall_score=overall,
            suggestions=suggestions,
            issues=issues,
            confidence=confidence,
            reasoning=(
                f"Max revisions ({thresholds.max_revisions}) reached without meeting threshold "
                f"({overall:.2f} < {thresholds.approve_min})"
            ),
            metadata={"revision_count": revision_count},
        )

    if overall >= thresholds.approve_min and confidence >= thresholds.confidence_floor:
        decision = ReviewDecision.APPROVED
        reasoning = f"Quality {overall:.2f} >= {thresholds.approve_min} and confidence high"
    elif overall <= thresholds.reject_below:
        decision = ReviewDecision.REJECT
        reasoning = f"Quality {overall:.2f} below reject threshold {thresholds.reject_below}"
    elif overall >= thresholds.revise_min:
        decision = ReviewDecision.REVISE
        reasoning = f"Quality {overall:.2f} above revise floor; iterating"
    else:
        decision = ReviewDecision.REJECT
        reasoning = f"Quality {overall:.2f} below revise floor {thresholds.revise_min}"

    return ReviewVerdict(
        decision=decision,
        overall_score=overall,
        suggestions=suggestions,
        issues=issues,
        confidence=confidence,
        reasoning=reasoning,
        metadata={"revision_count": revision_count},
    )


def _confidence_from_scores(review_output: dict[str, Any]) -> float:
    reviews = review_output.get("reviews", {})
    if not isinstance(reviews, dict) or not reviews:
        return 0.6
    scores: list[float] = []
    for value in reviews.values():
        if not isinstance(value, dict):
            continue
        for sub in value.get("scores", {}).values():
            try:
                scores.append(float(sub))
            except (TypeError, ValueError):
                continue
    if not scores:
        return 0.6
    avg = sum(scores) / len(scores)
    spread = max(scores) - min(scores)
    return max(0.0, min(1.0, avg - spread * 0.3))

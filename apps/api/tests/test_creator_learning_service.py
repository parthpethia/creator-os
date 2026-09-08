import pytest
from uuid import uuid4

from app.schemas.dna import CreatorProfileOut
from app.services.creator_learning_service import CreatorLearningService
from app.services.factory import (
    creator_learning_service,
    pattern_repo,
    learning_proposal_repo,
    creator_profiles_repo,
)


@pytest.mark.asyncio
async def test_pattern_detection_thresholds_and_confidence():
    service = CreatorLearningService()
    user_id = uuid4()

    # 1. Test insufficient data: only 2 observations
    small_evidence = [
        {
            "id": str(uuid4()),
            "source_id": f"vid_{i}",
            "metric": "views",
            "comparison_value": 1.8,
            "relative_delta": 0.8,
            "metadata": {"features": {"hook_type": "QUESTION", "format": "short-form", "duration_bucket": "30-45s"}},
        }
        for i in range(2)
    ]
    patterns_small = service.detect_patterns_from_evidence(user_id=user_id, evidence_list=small_evidence)
    hook_pat = next(p for p in patterns_small if p["pattern_key"] == "hook:question")
    # Must be EMERGING, never STRONG when sample < 3
    assert hook_pat["status"] == "EMERGING"
    assert hook_pat["observation_count"] == 2

    # 2. Test strong winning pattern: 10 consistent observations
    strong_evidence = [
        {
            "id": str(uuid4()),
            "source_id": f"vid_{i}",
            "metric": "views",
            "comparison_value": 1.85,
            "relative_delta": 0.85,
            "metadata": {"features": {"hook_type": "QUESTION", "format": "short-form", "duration_bucket": "30-45s"}},
        }
        for i in range(10)
    ]
    patterns_strong = service.detect_patterns_from_evidence(user_id=user_id, evidence_list=strong_evidence)
    hook_pat_strong = next(p for p in patterns_strong if p["pattern_key"] == "hook:question")
    assert hook_pat_strong["status"] == "STRONG"
    assert hook_pat_strong["direction"] == "POSITIVE"
    assert hook_pat_strong["confidence"] >= 0.70
    assert hook_pat_strong["strength"] >= 1.80

    # 3. Test negative pattern: 6 observations consistently underperforming
    weak_evidence = [
        {
            "id": str(uuid4()),
            "source_id": f"vid_weak_{i}",
            "metric": "views",
            "comparison_value": 0.60,
            "relative_delta": -0.40,
            "metadata": {"features": {"topic": "motivation", "format": "long-form"}},
        }
        for i in range(6)
    ]
    patterns_weak = service.detect_patterns_from_evidence(user_id=user_id, evidence_list=weak_evidence)
    topic_pat_weak = next(p for p in patterns_weak if p["pattern_key"] == "topic:motivation")
    assert topic_pat_weak["direction"] == "NEGATIVE"
    assert topic_pat_weak["strength"] <= 0.75
    assert topic_pat_weak["status"] == "OBSERVED"


@pytest.mark.asyncio
async def test_learning_proposals_and_approval_workflow():
    user_id = uuid4()

    # Setup profile
    profile = CreatorProfileOut(
        user_id=user_id,
        tone="Direct, Tactical",
        hook_style="Statement",
        hook_style_patterns=["Direct"],
        pacing="Fast",
        cta_style="Tactical",
        content_pillars=["SaaS Strategy"],
        strategic_strengths=[],
        opportunity_gaps=[],
        creator_rules_summary=[],
        confidence_score=70,
        profile_version=1,
    )
    await creator_profiles_repo.upsert(user_id, profile)

    # Save a strong pattern
    pattern = await pattern_repo.upsert(
        user_id=user_id,
        pattern_data={
            "pattern_type": "HOOK",
            "pattern_key": "hook:question",
            "statement": "Question hooks outperform baseline by +85% views across 12 videos.",
            "direction": "POSITIVE",
            "strength": 1.85,
            "confidence": 0.88,
            "observation_count": 12,
            "status": "STRONG",
        },
    )

    # Generate proposals
    proposals = await creator_learning_service.generate_proposals_for_patterns(
        user_id=user_id,
        patterns=[pattern],
    )
    assert len(proposals) == 1
    prop = proposals[0]
    assert prop["status"] == "PENDING"
    assert "Question" in prop["proposal_text"]

    # Approve proposal
    approval_res = await creator_learning_service.approve_proposal(
        user_id=user_id,
        proposal_id=prop["id"],
    )
    assert approval_res is not None
    assert approval_res["proposal"]["status"] == "APPROVED"
    assert approval_res["new_version"] == 2

    # Verify updated profile has learned pattern
    updated_profile = await creator_profiles_repo.get_by_user(user_id)
    assert "Question" in updated_profile.hook_style_patterns
    assert updated_profile.profile_version == 2

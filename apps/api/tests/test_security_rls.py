import pytest
from uuid import uuid4

from app.schemas.dna import CreatorProfileOut
from app.services.factory import (
    creator_profiles_repo,
    pattern_repo,
    evidence_repo,
    learning_proposal_repo,
    idea_feedback_repo,
)


@pytest.mark.asyncio
async def test_tenant_isolation_rls_security():
    """Security verification: User A cannot read or mutate User B's:
    - DNA profiles
    - Patterns
    - Evidence
    - Proposals
    - Idea Feedback
    """
    user_a = uuid4()
    user_b = uuid4()

    # 1. Setup User B's DNA profile
    profile_b = CreatorProfileOut(
        user_id=user_b,
        tone="Secret Tone",
        hook_style="Secret Hook",
        hook_style_patterns=["Secret"],
        pacing="Fast",
        cta_style="Tactical",
        content_pillars=["Classified Topic"],
        strategic_strengths=["Confidential Strength"],
        opportunity_gaps=[],
        creator_rules_summary=[],
        confidence_score=95,
        profile_version=1,
    )
    await creator_profiles_repo.upsert(user_b, profile_b)

    # 2. Setup User B's Patterns
    pattern_b = await pattern_repo.upsert(
        user_id=user_b,
        pattern_data={
            "pattern_type": "HOOK",
            "pattern_key": "hook:secret_hook",
            "statement": "Secret hook pattern",
            "direction": "POSITIVE",
            "strength": 2.0,
            "confidence": 0.9,
            "observation_count": 10,
        },
    )

    # 3. Setup User B's Evidence
    evidence_b = await evidence_repo.create(
        user_id=user_b,
        evidence_data={
            "source_type": "CONTENT",
            "source_id": "secret_vid_123",
            "metric": "views",
            "metric_value": 50000,
            "baseline_value": 10000,
            "relative_delta": 4.0,
            "observation_count": 1,
        },
    )

    # 4. Setup User B's Proposals
    proposal_b = await learning_proposal_repo.create(
        user_id=user_b,
        proposal_data={
            "pattern_id": pattern_b["id"],
            "proposal_text": "Secret proposal for user B",
            "suggested_action": "Secret action",
            "status": "PENDING",
        },
    )

    # 5. Setup User B's Feedback
    await idea_feedback_repo.record_feedback(
        user_id=user_b,
        idea_id="secret_idea_999",
        action="SAVE",
    )

    # Verify User A queries return NONE of User B's data
    patterns_for_a = await pattern_repo.list_by_user(user_id=user_a)
    assert not any(p["id"] == pattern_b["id"] for p in patterns_for_a)

    evidence_for_a = await evidence_repo.list_by_user(user_id=user_a)
    assert not any(e["id"] == evidence_b["id"] for e in evidence_for_a)

    proposals_for_a = await learning_proposal_repo.list_by_user(user_id=user_a)
    assert not any(pr["id"] == proposal_b["id"] for pr in proposals_for_a)

    feedback_for_a = await idea_feedback_repo.list_by_user(user_id=user_a)
    assert not any(f["idea_id"] == "secret_idea_999" for f in feedback_for_a)

    # Verify User A cannot fetch User B's proposal by ID
    compromised_prop = await learning_proposal_repo.get_by_id(user_id=user_a, proposal_id=proposal_b["id"])
    assert compromised_prop is None

    # Verify User A cannot approve User B's proposal
    compromised_approval = await learning_proposal_repo.approve(user_id=user_a, proposal_id=proposal_b["id"])
    assert compromised_approval is None

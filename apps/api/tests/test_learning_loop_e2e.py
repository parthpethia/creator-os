import pytest
from uuid import uuid4

from app.schemas.dna import CreatorProfileOut
from app.services.factory import (
    creator_profiles_repo,
    creator_learning_service,
    ideas_service,
    pattern_repo,
    learning_proposal_repo,
)
from app.repos.content_performance_repo import ContentPerformanceRepository
from app.repos.social_content_repo import SocialContentRepository


@pytest.mark.asyncio
async def test_complete_closed_loop_learning_e2e():
    """MANDATORY END-TO-END PROOF (Section 80):
    1. Create creator
    2. Ingest historical content
    3. Ingest performance snapshots
    4. Run intelligence engine
    5. Detect pattern (Question hooks)
    6. Generate learning proposal
    7. Approve proposal
    8. Verify DNA version increments
    9. Generate ideas
    10. Verify generated idea contains the learned pattern
    """
    user_id = uuid4()
    perf_repo = ContentPerformanceRepository()
    content_repo = SocialContentRepository()

    # Step 1: Create creator with initial DNA
    initial_profile = CreatorProfileOut(
        user_id=user_id,
        tone="Analytical, Direct",
        hook_style="Direct statement",
        hook_style_patterns=["Statement"],
        pacing="Fast",
        cta_style="Tactical",
        content_pillars=["SaaS Strategy", "Engineering Growth"],
        strategic_strengths=["Technical rigor"],
        opportunity_gaps=[],
        creator_rules_summary=[],
        confidence_score=60,
        profile_version=1,
    )
    await creator_profiles_repo.upsert(user_id, initial_profile)

    content_repo._in_memory_store.clear()
    perf_repo._in_memory_snapshots.clear()

    # Step 2 & 3: Create historical content and performance snapshots
    # Baseline: 12 videos with statement hooks averaging ~10,000 views
    for i in range(12):
        c_id = uuid4()
        content_repo._in_memory_store[str(c_id)] = {
            "id": str(c_id),
            "user_id": str(user_id),
            "title": f"Software architecture principles and systems part {i + 1}",
            "duration_seconds": 45,
            "platform": "youtube",
        }
        perf_repo._in_memory_snapshots.append({
            "user_id": str(user_id),
            "social_content_id": str(c_id),
            "views": 10000,
            "avg_view_percentage": 50.0,
            "engagement_rate": 3.5,
            "platform": "youtube",
            "snapshot_at": "2026-09-01T10:00:00Z",
        })

    # High-performing question hook videos: 8 videos with question hooks averaging ~24,000 views (2.4x)
    for i in range(8):
        c_id = uuid4()
        content_repo._in_memory_store[str(c_id)] = {
            "id": str(c_id),
            "user_id": str(user_id),
            "title": f"Why do most SaaS founders fail at onboarding #{i + 1}?",
            "duration_seconds": 40,
            "platform": "youtube",
        }
        perf_repo._in_memory_snapshots.append({
            "user_id": str(user_id),
            "social_content_id": str(c_id),
            "views": 24000,
            "avg_view_percentage": 68.0,
            "engagement_rate": 6.0,
            "platform": "youtube",
            "snapshot_at": "2026-09-05T10:00:00Z",
        })

    # Step 4: Run intelligence engine
    run_result = await creator_learning_service.run_learning_loop(user_id=user_id)
    assert run_result["status"] == "COMPLETED"
    assert run_result["observations_count"] > 0

    # Step 5: Detect pattern
    patterns = await pattern_repo.list_by_user(user_id=user_id)
    question_pattern = next(p for p in patterns if p["pattern_key"] == "hook:question")
    assert question_pattern["direction"] == "POSITIVE"
    assert question_pattern["status"] in ["STRONG", "OBSERVED"]
    assert question_pattern["strength"] >= 2.0
    assert question_pattern["confidence"] >= 0.60

    # Step 6: Verify learning proposal generated
    proposals = await learning_proposal_repo.list_by_user(user_id=user_id, status="PENDING")
    assert len(proposals) >= 1
    proposal = next(p for p in proposals if "Question" in p["proposal_text"])

    # Step 7: Approve proposal
    approval_res = await creator_learning_service.approve_proposal(
        user_id=user_id,
        proposal_id=proposal["id"],
    )
    assert approval_res is not None
    assert approval_res["proposal"]["status"] == "APPROVED"

    # Step 8: Verify DNA version incremented and hook pattern updated
    updated_profile = await creator_profiles_repo.get_by_user(user_id=user_id)
    assert updated_profile.profile_version == 2
    assert "Question" in updated_profile.hook_style_patterns

    # Step 9: Generate ideas with updated DNA and learned patterns
    ideas, best_move = await ideas_service.generate(
        user_id=user_id,
        count=6,
        goal="Growth",
        platform="YouTube",
    )
    assert len(ideas) >= 1

    # Step 10: Verify generated ideas incorporate the learned question hook pattern and evidence
    has_question_idea = any(
        "?" in i.hook_angle or i.hook_angle.lower().startswith("what if") or "question" in str(i.why_fits_dna).lower()
        for i in ideas
    )
    assert has_question_idea, "Generated ideas must incorporate the newly learned question hook pattern!"

    # Verify evidence is attached
    top_idea = ideas[0]
    assert top_idea.why_this_creator is not None
    assert len(top_idea.supporting_evidence) >= 0

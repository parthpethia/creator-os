import pytest
from uuid import uuid4

from app.schemas.dna import CreatorProfileOut
from app.services.factory import (
    creator_profiles_repo,
    creator_learning_service,
    ideas_service,
    pattern_repo,
)
from app.repos.content_performance_repo import ContentPerformanceRepository
from app.repos.social_content_repo import SocialContentRepository


@pytest.mark.asyncio
async def test_evidence_flip_recommendation_inversion():
    """THE DECISIVE PROOF (Section 83):
    Scenario A:
      Topic X (Pricing) = WINNER (2.5x baseline)
      Topic Y (Motivation) = LOSER (0.5x baseline)
      Generate ideas -> Top recommendations must favor Pricing, suppress Motivation.

    Then Invert:
    Scenario B:
      Topic X (Pricing) = LOSER (0.5x baseline)
      Topic Y (Motivation) = WINNER (2.5x baseline)
      Generate ideas -> Top recommendations must invert: favor Motivation, suppress Pricing.

    This mathematically proves recommendations change according to empirical evidence!
    """
    user_id = uuid4()
    perf_repo = ContentPerformanceRepository()
    content_repo = SocialContentRepository()

    profile = CreatorProfileOut(
        user_id=user_id,
        tone="Strategic, Authoritative",
        hook_style="Contrarian",
        hook_style_patterns=["Contrarian"],
        pacing="Fast",
        cta_style="Tactical",
        content_pillars=["Pricing Strategy", "Motivation Mindset"],
        strategic_strengths=["Framework design"],
        opportunity_gaps=[],
        creator_rules_summary=[],
        confidence_score=75,
        profile_version=1,
    )
    await creator_profiles_repo.upsert(user_id, profile)
    creator_learning_service.content_repo = content_repo
    creator_learning_service.performance_repo = perf_repo
    creator_learning_service.evidence_engine.content_repo = content_repo
    creator_learning_service.evidence_engine.performance_repo = perf_repo

    # ----------------------------------------------------
    # SCENARIO A: Topic X (Pricing) is Winner, Topic Y (Motivation) is Loser
    # ----------------------------------------------------
    perf_repo._in_memory_snapshots.clear()
    content_repo._in_memory_store.clear()

    # Baseline: 12 neutral posts at 10,000 views
    for i in range(12):
        c_id = uuid4()
        content_repo._in_memory_store[str(c_id)] = {
            "id": str(c_id),
            "user_id": str(user_id),
            "title": f"General engineering workflow #{i + 1}",
            "duration_seconds": 45,
            "platform": "youtube",
        }
        perf_repo._in_memory_snapshots.append({
            "user_id": str(user_id),
            "social_content_id": str(c_id),
            "views": 10000,
            "avg_view_percentage": 50.0,
            "platform": "youtube",
            "snapshot_at": "2026-09-01T10:00:00Z",
        })

    # Topic X (Pricing): 8 videos @ 25,000 views (2.5x baseline) -> WINNER
    for i in range(8):
        c_id = uuid4()
        content_repo._in_memory_store[str(c_id)] = {
            "id": str(c_id),
            "user_id": str(user_id),
            "title": f"Pricing strategy teardown that doubled revenue #{i + 1}",
            "duration_seconds": 40,
            "platform": "youtube",
        }
        perf_repo._in_memory_snapshots.append({
            "user_id": str(user_id),
            "social_content_id": str(c_id),
            "views": 25000,
            "avg_view_percentage": 65.0,
            "platform": "youtube",
            "snapshot_at": "2026-09-04T10:00:00Z",
        })

    # Topic Y (Motivation): 8 videos @ 5,000 views (0.5x baseline) -> LOSER
    for i in range(8):
        c_id = uuid4()
        content_repo._in_memory_store[str(c_id)] = {
            "id": str(c_id),
            "user_id": str(user_id),
            "title": f"Motivation mindset and daily founder routine #{i + 1}",
            "duration_seconds": 50,
            "platform": "youtube",
        }
        perf_repo._in_memory_snapshots.append({
            "user_id": str(user_id),
            "social_content_id": str(c_id),
            "views": 5000,
            "avg_view_percentage": 35.0,
            "platform": "youtube",
            "snapshot_at": "2026-09-04T10:00:00Z",
        })

    # Run intelligence loop for Scenario A
    await creator_learning_service.run_learning_loop(user_id=user_id)

    # Verify detected patterns in Scenario A
    patterns_a = await pattern_repo.list_by_user(user_id=user_id)
    pricing_pattern_a = next(p for p in patterns_a if "pricing" in p["pattern_key"].lower())
    motivation_pattern_a = next(p for p in patterns_a if "motivation" in p["pattern_key"].lower())

    assert pricing_pattern_a["direction"] == "POSITIVE"
    assert pricing_pattern_a["strength"] >= 2.0
    assert motivation_pattern_a["direction"] == "NEGATIVE"
    assert motivation_pattern_a["strength"] <= 0.60

    # Generate ideas for Scenario A
    ideas_a, _ = await ideas_service.generate(user_id=user_id, count=6, goal="Growth")

    # In Scenario A, pricing ideas MUST be recommended and motivation MUST NOT dominate top ranks
    pricing_titles_a = [i.topic_title for i in ideas_a if "pricing" in i.topic_title.lower()]
    motivation_titles_a = [i.topic_title for i in ideas_a if "motivation" in i.topic_title.lower()]

    assert len(pricing_titles_a) > 0, "Scenario A must generate pricing ideas!"
    assert len(motivation_titles_a) == 0, "Scenario A must suppress negative motivation ideas!"

    # ----------------------------------------------------
    # SCENARIO B: INVERT THE EVIDENCE!
    # Topic X (Pricing) is now LOSER (5,000 views = 0.5x)
    # Topic Y (Motivation) is now WINNER (25,000 views = 2.5x)
    # ----------------------------------------------------
    perf_repo._in_memory_snapshots.clear()
    content_repo._in_memory_store.clear()

    # Baseline: 12 neutral posts at 10,000 views
    for i in range(12):
        c_id = uuid4()
        content_repo._in_memory_store[str(c_id)] = {
            "id": str(c_id),
            "user_id": str(user_id),
            "title": f"General engineering workflow #{i + 1}",
            "duration_seconds": 45,
            "platform": "youtube",
        }
        perf_repo._in_memory_snapshots.append({
            "user_id": str(user_id),
            "social_content_id": str(c_id),
            "views": 10000,
            "avg_view_percentage": 50.0,
            "platform": "youtube",
            "snapshot_at": "2026-09-01T10:00:00Z",
        })

    # Inverted: Topic X (Pricing) performs poorly @ 5,000 views (0.5x)
    for i in range(8):
        c_id = uuid4()
        content_repo._in_memory_store[str(c_id)] = {
            "id": str(c_id),
            "user_id": str(user_id),
            "title": f"Pricing strategy teardown that doubled revenue #{i + 1}",
            "duration_seconds": 40,
            "platform": "youtube",
        }
        perf_repo._in_memory_snapshots.append({
            "user_id": str(user_id),
            "social_content_id": str(c_id),
            "views": 5000,
            "avg_view_percentage": 35.0,
            "platform": "youtube",
            "snapshot_at": "2026-09-04T10:00:00Z",
        })

    # Inverted: Topic Y (Motivation) performs strongly @ 25,000 views (2.5x)
    for i in range(8):
        c_id = uuid4()
        content_repo._in_memory_store[str(c_id)] = {
            "id": str(c_id),
            "user_id": str(user_id),
            "title": f"Motivation mindset and daily founder routine #{i + 1}",
            "duration_seconds": 50,
            "platform": "youtube",
        }
        perf_repo._in_memory_snapshots.append({
            "user_id": str(user_id),
            "social_content_id": str(c_id),
            "views": 25000,
            "avg_view_percentage": 65.0,
            "platform": "youtube",
            "snapshot_at": "2026-09-04T10:00:00Z",
        })

    # Run intelligence loop for Scenario B
    await creator_learning_service.run_learning_loop(user_id=user_id)

    # Verify detected patterns have inverted in Scenario B
    patterns_b = await pattern_repo.list_by_user(user_id=user_id)
    pricing_pattern_b = next(p for p in patterns_b if "pricing" in p["pattern_key"].lower())
    motivation_pattern_b = next(p for p in patterns_b if "motivation" in p["pattern_key"].lower())

    assert pricing_pattern_b["direction"] == "NEGATIVE", "Pricing must now be detected as NEGATIVE!"
    assert motivation_pattern_b["direction"] == "POSITIVE", "Motivation must now be detected as POSITIVE!"

    # Generate ideas for Scenario B
    ideas_b, _ = await ideas_service.generate(user_id=user_id, count=6, goal="Growth")

    # In Scenario B, the recommendations MUST flip!
    pricing_titles_b = [i.topic_title for i in ideas_b if "pricing" in i.topic_title.lower()]
    motivation_titles_b = [i.topic_title for i in ideas_b if "motivation" in i.topic_title.lower()]

    assert len(motivation_titles_b) > 0, "Scenario B must now recommend motivation ideas!"
    assert len(pricing_titles_b) == 0, "Scenario B must now suppress underperforming pricing ideas!"

    # Decisive Assertion: The recommended sets between Scenario A and Scenario B must be materially different!
    set_a = {i.topic_title for i in ideas_a}
    set_b = {i.topic_title for i in ideas_b}
    assert set_a != set_b, "CRITICAL: Recommendation set must materially invert when evidence is flipped!"

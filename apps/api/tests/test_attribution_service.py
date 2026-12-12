import pytest
from uuid import uuid4

from app.schemas.ideas import IdeaOut
from app.services.factory import (
    attribution_service,
    ideas_repo,
    generated_scripts_repo,
    scripts_service,
)
from app.repos.content_performance_repo import ContentPerformanceRepository
from app.repos.social_content_repo import SocialContentRepository


@pytest.mark.asyncio
async def test_attribution_chain_and_outcome():
    user_id = uuid4()
    idea_id = uuid4()
    script_id = uuid4()
    content_id = uuid4()

    # 1. Setup idea
    idea = IdeaOut(
        id=idea_id,
        user_id=user_id,
        topic_title="Why pricing low kills early startups",
        hook_angle="What if your pricing is the problem?",
        why_fits_dna="Fits strategic teaching",
        creator_alignment_rationale="High leverage topic",
        recommended_format="short-form",
        category="Authority",
        strategic_goal="Growth",
        strategic_value_score=92,
    )
    await ideas_repo.replace_for_user(user_id, [idea])

    # 2. Setup script linked to idea
    from app.schemas.scripts import GeneratedScriptOut
    script_model = GeneratedScriptOut(
        id=script_id,
        user_id=user_id,
        idea_id=idea_id,
        selected_format="short-form",
        title=idea.topic_title,
        hook=idea.hook_angle,
        body="Test script body",
        cta="Subscribe",
        structure_json={"hook": [idea.hook_angle]},
        creator_notes=["Keep concise"],
        voice_match_score=85,
        tone_match_score=85,
        hook_match_score=85,
        strategic_alignment_score=85,
        export_payload={"format": "short-form"},
    )
    await generated_scripts_repo.create(user_id=user_id, script=script_model)

    # 3. Creator confirms published video came from this script
    link_res = await attribution_service.link_script_to_social_content(
        user_id=user_id,
        script_id=script_id,
        social_content_id=content_id,
        attribution_method="CREATOR_CONFIRMED",
    )
    assert link_res["attribution_method"] == "CREATOR_CONFIRMED"

    # 4. Ingest performance snapshot: 30,000 views (vs baseline 10,000 views = 3.0x)
    perf_repo = ContentPerformanceRepository()
    perf_repo._in_memory_snapshots.append({
        "user_id": str(user_id),
        "social_content_id": str(content_id),
        "views": 30000,
        "avg_view_percentage": 70.0,
        "platform": "youtube",
        "snapshot_at": "2026-09-08T12:00:00Z",
    })

    # Add baseline snapshots
    for _ in range(5):
        perf_repo._in_memory_snapshots.append({
            "user_id": str(user_id),
            "views": 10000,
            "avg_view_percentage": 50.0,
            "platform": "youtube",
            "snapshot_at": "2026-09-01T12:00:00Z",
        })

    # 5. Evaluate idea outcome
    outcomes = await attribution_service.evaluate_idea_outcomes(user_id=user_id)
    assert len(outcomes) >= 1
    matched_outcome = next(o for o in outcomes if o["idea_id"] == str(idea_id))
    assert matched_outcome["outcome_status"] == "SUCCESS"
    assert matched_outcome["views"] == 30000

    # 6. Retrieve full lineage chain
    chain = await attribution_service.get_attribution_chain(user_id=user_id, idea_id=idea_id)
    assert chain["idea"] is not None
    assert str(chain["script"].id) == str(script_id)
    assert chain["outcome_status"] == "SUCCESS"

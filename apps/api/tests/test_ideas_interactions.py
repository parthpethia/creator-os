import pytest
from uuid import uuid4
from fastapi.testclient import TestClient

from app.main import app
from app.core.dependencies import get_current_user_id
from app.schemas.dna import CreatorProfileOut
from app.services.factory import creator_profiles_repo

client = TestClient(app)

@pytest.fixture
def test_user():
    user_id = uuid4()
    app.dependency_overrides[get_current_user_id] = lambda: user_id

    # Create dummy DNA profile
    profile = CreatorProfileOut(
        user_id=user_id,
        tone="Educational, Direct",
        hook_style="Contrarian opener",
        hook_style_patterns=["Contrarian opener", "Outcome promise"],
        pacing="Fast hook, rapid delivery",
        cta_style="Authority-led CTA",
        content_pillars=["Creator Strategy", "Audience Growth"],
        strategic_strengths=["Clear educational framing"],
        opportunity_gaps=["Emotional resonance"],
        creator_rules_summary=["Lead with a problem"],
        brand_rules=["Never say guys"],
        avoid_words=["guys", "guru"],
        preferred_words=["framework", "operational"],
        confidence_score=90,
    )
    import asyncio
    asyncio.run(creator_profiles_repo.save_new_version(user_id=user_id, profile=profile))

    yield user_id
    app.dependency_overrides.clear()

def test_ideas_full_lifecycle(test_user):
    # 1. Generate ideas
    gen_res = client.post("/api/v1/ideas/generate", json={"count": 5, "goal": "Growth"})
    assert gen_res.status_code == 200, gen_res.text
    data = gen_res.json()
    assert len(data["ideas"]) >= 1
    first_idea = data["ideas"][0]
    idea_id = first_idea["id"]
    assert "scores" in first_idea
    assert first_idea["scores"]["creator_fit"] >= 80

    # 2. Toggle save idea
    save_res = client.patch(f"/api/v1/ideas/{idea_id}/save", json={"is_saved": True})
    assert save_res.status_code == 200, save_res.text
    saved_idea = save_res.json()
    assert saved_idea["is_saved"] is True

    # 3. Create custom idea
    custom_res = client.post("/api/v1/ideas/custom", json={
        "topic": "AI Automation for Newsletter Writers",
        "goal": "Monetization",
        "format": "short-form"
    })
    assert custom_res.status_code == 200, custom_res.text
    custom_idea = custom_res.json()
    assert "AI Automation for Newsletter Writers" in custom_idea["topic_title"]
    assert custom_idea["is_saved"] is True
    assert "scores" in custom_idea

    # 4. Regenerate similar idea
    regen_res = client.post(f"/api/v1/ideas/{idea_id}/regenerate-similar")
    assert regen_res.status_code == 200, regen_res.text
    varied_idea = regen_res.json()
    assert varied_idea["id"] != idea_id
    assert "scores" in varied_idea

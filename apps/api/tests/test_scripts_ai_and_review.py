import pytest
from uuid import uuid4
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.scripts import (
    ScriptGenerateRequest,
    SectionRewriteRequest,
    ScriptUpdateRequest,
    GeneratedScriptOut,
)
from app.services.factory import scripts_service, creator_profiles_repo, ideas_repo
from app.schemas.dna import CreatorProfileOut
from app.schemas.ideas import IdeaOut
from app.core.dependencies import get_current_user_id

client = TestClient(app)
test_user_id = uuid4()

# Override auth dependency for tests
app.dependency_overrides[get_current_user_id] = lambda: test_user_id


@pytest.mark.asyncio
async def test_generate_script_with_ai():
    # Setup mock profile & idea in repos
    profile = CreatorProfileOut(
        user_id=test_user_id,
        tone="Educational, Direct",
        hook_style="Problem-first",
        hook_style_patterns=["Pattern interrupt"],
        pacing="Fast-paced",
        cta_style="Tactical",
        content_pillars=["Creator Strategy", "Audience Growth"],
        strategic_strengths=["Clarity"],
        opportunity_gaps=[],
        creator_rules_summary=["Never say guys", "Always use practical examples"],
        confidence_score=90,
    )
    await creator_profiles_repo.upsert(test_user_id, profile)

    idea = IdeaOut(
        id=uuid4(),
        user_id=test_user_id,
        topic_title="How to Scale Organic Content",
        hook_angle="Most creators waste 80% of their time on low-leverage editing.",
        why_fits_dna="Matches educational tone.",
        creator_alignment_rationale="High strategic leverage.",
        recommended_format="short-form",
        category="strategy",
        strategic_goal="growth",
        strategic_value_score=92,
    )
    await ideas_repo.replace_for_user(test_user_id, [idea])

    req = ScriptGenerateRequest(
        idea_id=idea.id,
        selected_format="short-form",
        make_more_viral=False,
        make_more_authority_driven=True,
    )

    script = await scripts_service.generate_script(user_id=test_user_id, request=req)
    assert script.id is not None
    assert script.title == idea.topic_title
    assert script.hook is not None and len(script.hook) > 0
    assert script.body is not None and len(script.body) > 0
    assert script.cta is not None and len(script.cta) > 0
    assert script.structure_json is not None
    assert "hook" in script.structure_json
    assert script.voice_match_score >= 80


@pytest.mark.asyncio
async def test_rewrite_section():
    req = SectionRewriteRequest(
        section="hook",
        current_text="Here are 3 tips to grow your audience.",
        instruction="Make it punchier and add curiosity",
    )
    res = await scripts_service.rewrite_section(user_id=test_user_id, req=req)
    assert res.section == "hook"
    assert res.rewritten_text is not None and len(res.rewritten_text) > 0
    assert len(res.alternatives) > 0


@pytest.mark.asyncio
async def test_audit_and_update_script():
    # Generate draft script first
    script_in = GeneratedScriptOut(
        id=uuid4(),
        user_id=test_user_id,
        idea_id=uuid4(),
        selected_format="short-form",
        title="Test Script for Audit",
        hook="Hey guys, welcome back to my channel today!",
        body="Today I want to talk about productivity for creators. It is really important to stay focused.",
        cta="Subscribe for more videos.",
        structure_json={"hook": ["Hey guys"], "body": ["productivity"], "cta": ["Subscribe"]},
        creator_notes=["Keep it crisp."],
        voice_match_score=90,
        tone_match_score=90,
        hook_match_score=85,
        strategic_alignment_score=90,
        export_payload={"format": "short-form"},
    )
    saved = await scripts_service.save_draft(user_id=test_user_id, script=script_in)

    # Run audit
    audit = await scripts_service.audit_script(user_id=test_user_id, script_id=saved.id)
    assert audit.overall_score > 0
    assert audit.hook_score > 0
    assert audit.retention_risk in ("low", "medium", "high")
    assert len(audit.recommendations) > 0

    # Update script with proposed fix
    rec = audit.recommendations[0]
    update_req = ScriptUpdateRequest(hook=rec.proposed_text)
    updated = await scripts_service.update_script(user_id=test_user_id, script_id=saved.id, req=update_req)
    assert updated.hook == rec.proposed_text


def test_script_http_endpoints():
    import jwt
    from app.core.config import get_settings
    settings = get_settings()
    secret = settings.supabase_jwt_secret or "creator_os_default_secret_key_32bytes"
    token = jwt.encode({"sub": str(test_user_id)}, secret, algorithm="HS256")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Section rewrite endpoint
    rewrite_payload = {
        "section": "hook",
        "current_text": "Hey everyone, check this out.",
        "instruction": "Make it punchier",
    }
    r = client.post("/api/v1/scripts/section/rewrite", json=rewrite_payload, headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert data["section"] == "hook"
    assert "rewritten_text" in data
    assert len(data["alternatives"]) > 0

    # 2. Latest script endpoint
    r_lat = client.get("/api/v1/scripts/latest", headers=headers)
    assert r_lat.status_code == 200

    # 3. Workspace state endpoint
    r_ws = client.get("/api/v1/workspace/state", headers=headers)
    assert r_ws.status_code == 200
    ws_data = r_ws.json()
    assert "onboarding_status" in ws_data

    # 4. Workspace state update
    r_ws_patch = client.patch(
        "/api/v1/workspace/state",
        json={"onboarding_status": "profile_created", "profile_complete": True},
        headers=headers,
    )
    assert r_ws_patch.status_code == 200
    assert r_ws_patch.json()["onboarding_status"] == "profile_created"
    assert r_ws_patch.json()["profile_complete"] is True




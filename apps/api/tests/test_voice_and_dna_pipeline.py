"""Comprehensive tests for automatic voice ingestion, honest embeddings, hybrid Creator DNA, and product integration."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from uuid import UUID

import jwt
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.schemas.scripts import UploadedScriptOut
from app.services.factory import (
    ai_service,
    brand_voice_repo,
    embedding_service,
    voice_embeddings_repo,
    voice_ingest_service,
)
from app.services.voice_ingest_service import VoiceIngestService
from tests.in_memory_supabase import InMemorySupabaseClient


def _auth_headers(user_id: str) -> dict[str, str]:
    settings = get_settings()
    secret = settings.supabase_jwt_secret or "mock-jwt-secret-key-for-ci-testing-32-chars"
    token = jwt.encode({"sub": str(user_id)}, secret, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


def _llm_resp(*, text: str, model: str, provider: str, tokens_used: int):
    return SimpleNamespace(text=text, model=model, provider=provider, tokens_used=tokens_used)


def test_auto_voice_ingestion_chunking_honest_fallback_and_prompt_injection(monkeypatch):
    client = TestClient(app)
    uid = "22222222-2222-2222-2222-222222222001"
    headers = _auth_headers(uid)

    # Ensure no live embedding provider -> honest lexical fallback with embedding=None
    monkeypatch.setattr(embedding_service, "is_semantic_available", lambda: False)

    script_text = (
        "Most creators lose viewers in the first 3 seconds because they warm up too slowly.\n\n"
        "Here is why my 3-part retention framework fixes that immediately: "
        "First, open with the counter-intuitive constraint. Second, demonstrate a concrete before-and-after breakdown.\n\n"
        "Save this checklist for your next recording session."
    )
    up_res = client.post(
        "/api/v1/scripts/upload",
        json={"scripts": [{"source_type": "paste", "raw_text": script_text}]},
        headers=headers,
    )
    assert up_res.status_code == 200, up_res.text
    script_id = up_res.json()["scripts"][0]["id"]

    # Automatic voice ingestion should have created linked chunks with no fake hash embeddings
    voice_profile = asyncio.run(brand_voice_repo.get_default(UUID(uid)))
    assert voice_profile is not None
    chunks = asyncio.run(voice_embeddings_repo.fetch_all_chunks(UUID(uid), voice_profile.id))
    assert len(chunks) >= 2
    assert any(str(c.get("content_id")) == str(script_id) for c in chunks)
    assert all(c.get("embedding") is None for c in chunks)
    assert all(c.get("embedding_status") == "unavailable" for c in chunks)
    assert any(c.get("chunk_type") in {"hook", "explanation", "cta"} for c in chunks)

    # Analyze Creator DNA
    dna_res = client.post("/api/v1/dna/analyze", json={"refresh": True}, headers=headers)
    assert dna_res.status_code == 200, dna_res.text

    # Seed an idea
    ideas_res = client.post(
        "/api/v1/ideas/generate",
        json={"count": 4, "goal": "growth", "content_style": "short-form"},
        headers=headers,
    )
    assert ideas_res.status_code == 200
    idea_id = ideas_res.json()["ideas"][0]["id"]

    # Spy on LLM provider call during script generation to prove retrieved voice examples reach the prompt
    captured_prompts: list[str] = []

    class SpyProvider:
        async def generate(self, *, model, prompt, system=None, json_mode=False, max_tokens=1024):
            captured_prompts.append(prompt)
            return _llm_resp(
                text=json.dumps({
                    "title": "Prompt Injection Verified",
                    "hook": "Stop warming up your intro before making your main point.",
                    "body": "Body built with your voice examples.",
                    "cta": "Save this breakdown.",
                    "structure": {"hook": ["Line"], "body": ["Point"], "cta": ["Save"]},
                    "creator_notes": ["Matches voice corpus"],
                    "voice_match_score": 93,
                    "tone_match_score": 91,
                    "hook_match_score": 90,
                    "strategic_alignment_score": 94,
                }),
                model=model,
                provider="spy_openai",
                tokens_used=120,
            )

    monkeypatch.setattr(ai_service, "_get_active_provider", lambda: (SpyProvider(), "openai"))
    gen_res = client.post(
        "/api/v1/scripts/generate",
        json={
            "idea_id": idea_id,
            "selected_format": "short-form",
            "pov_instruction": "first_person",
        },
        headers=headers,
    )
    assert gen_res.status_code == 200, gen_res.text
    gen_data = gen_res.json()["script"]
    assert gen_data["pov_instruction"] == "first_person"
    assert gen_data["retrieved_chunk_count"] >= 1
    assert captured_prompts, "Expected live provider to receive generation prompt"
    prompt_sent = captured_prompts[0]
    assert "<creator_reference_examples>" in prompt_sent
    assert "first_person" in prompt_sent
    assert "retention framework" in prompt_sent or "first 3 seconds" in prompt_sent


def test_embedding_provider_available_stores_real_vector(monkeypatch):
    def fake_semantic_embed(text: str):
        return [0.25, 0.75, 0.0], "ready", "text-embedding-3-small", 12

    monkeypatch.setattr(voice_ingest_service.embedding_service, "get_semantic_embedding", fake_semantic_embed)

    uid = UUID("22222222-2222-2222-2222-222222222002")
    content_id = UUID("33333333-3333-3333-3333-333333333002")
    ingest_res = asyncio.run(
        voice_ingest_service.ingest_content_item(
            user_id=uid,
            content_id=content_id,
            raw_text="Real embedding test script with hook and framework steps.\n\nComment CHECK below.",
            content_format="short_form",
            language="en",
        )
    )
    assert ingest_res.chunk_count >= 1
    assert ingest_res.voice_id is not None
    stored = asyncio.run(voice_embeddings_repo.fetch_all_chunks(uid, ingest_res.voice_id))
    assert len(stored) >= 1
    assert stored[0]["embedding"] == str([0.25, 0.75, 0.0])
    assert stored[0]["embedding_status"] == "ready"
    assert stored[0]["embedding_model"] == "text-embedding-3-small"


def test_hybrid_dna_malformed_rejection_idempotency_formats_and_manual_edit_preservation(monkeypatch):
    client = TestClient(app)
    uid = "22222222-2222-2222-2222-222222222003"
    headers = _auth_headers(uid)

    short_script = (
        "Stop writing generic hooks. You only have 2 seconds to earn attention. "
        "Try this 3-part opening rule before your next upload."
    )
    long_script = "\n\n".join([
        "When I audited 40 creator channels last quarter, I noticed an unexpected pattern in retention.",
        "First, creators who used structured case studies kept 68% of viewers past minute three. "
        "In this deep dive I will walk through every section of our long-form blueprint so you can replicate it. "
        + " ".join(["Detailed story context and audience retention examples from real creator workshops."] * 14),
        "Subscribe and tell me which step you want broken down next.",
    ])

    for txt in (short_script, long_script):
        res = client.post(
            "/api/v1/scripts/upload",
            json={"scripts": [{"source_type": "paste", "raw_text": txt}]},
            headers=headers,
        )
        assert res.status_code == 200

    # 1. Malformed LLM JSON output / schema meta-object is safely rejected and falls back cleanly
    class SchemaBugProvider:
        async def generate(self, *, model, prompt, system=None, json_mode=False, max_tokens=1500):
            return _llm_resp(
                text=json.dumps({"$schema": "http://json-schema.org/draft-07/schema#", "properties": {"tone": {}}}),
                model=model,
                provider="buggy_ollama",
                tokens_used=50,
            )

    monkeypatch.setattr(ai_service, "_get_active_provider", lambda: (SchemaBugProvider(), "ollama"))
    fb_res = client.post("/api/v1/dna/analyze", json={"refresh": True}, headers=headers)
    assert fb_res.status_code == 200, fb_res.text
    fb_body = fb_res.json()
    assert fb_body["analysis_mode"] == "deterministic_fallback"
    assert fb_body["created_new_version"] is True
    v1_profile = fb_body["profile"]
    assert v1_profile["format_dna"]["short_form"] is not None
    assert v1_profile["format_dna"]["long_form"] is not None
    assert v1_profile["format_dna"]["pov"] is not None

    # 2. Valid structured LLM hybrid analysis upgrades cleanly
    class GoodDnaProvider:
        async def generate(self, *, model, prompt, system=None, json_mode=False, max_tokens=1500):
            return _llm_resp(
                text=json.dumps({
                    "primary_niche": "Creator Systems & Retention",
                    "secondary_niches": ["YouTube Strategy"],
                    "core_topics": ["Hook Optimization", "Retention Frameworks"],
                    "recurring_themes": ["Audit-backed experimentation"],
                    "target_audience": "Independent digital creators seeking predictable retention",
                    "creator_goals": ["Retention", "Trust"],
                    "communication_style": "Direct, practical, evidence-led",
                    "tone": "Direct, Analytical, Practical",
                    "natural_expressions": ["walk through", "counter-intuitive"],
                    "hook_style": "Diagnostic problem opener",
                    "hook_style_patterns": ["Stop generic opener", "Audit reveal"],
                    "storytelling_style": "Evidence-led case study",
                    "content_structures": ["Problem -> Framework -> Example -> Takeaway"],
                    "pacing": "Fast opening, structured depth in long-form",
                    "cta_style": "Specific worksheet / discussion prompt",
                    "pov_patterns": ["first_person", "second_person"],
                    "short_form_traits": {"summary": "Tight 2-second contrast hooks"},
                    "long_form_traits": {"summary": "Quarter-long audit case studies"},
                    "pov_traits": {"dominant_pov": "mixed", "narrative_use": "Alternates direct framing and personal audits"},
                    "strategic_strengths": ["Grounded case study data"],
                    "opportunity_gaps": ["Clearer episodic transitions"],
                    "creator_rules_summary": ["Anchor hooks in a concrete retention problem"],
                }),
                model=model,
                provider="live_openai",
                tokens_used=240,
            )

    monkeypatch.setattr(ai_service, "_get_active_provider", lambda: (GoodDnaProvider(), "openai"))
    llm_res = client.post("/api/v1/dna/analyze", json={"refresh": True}, headers=headers)
    assert llm_res.status_code == 200, llm_res.text
    llm_body = llm_res.json()
    assert llm_body["analysis_mode"] == "llm_hybrid"
    assert llm_body["profile"]["profile_version"] == 2

    # 3. Repeated click without changes -> idempotent
    repeat_res = client.post("/api/v1/dna/analyze", json={"refresh": True}, headers=headers)
    assert repeat_res.status_code == 200
    assert repeat_res.json()["reused_existing"] is True
    assert repeat_res.json()["created_new_version"] is False
    assert repeat_res.json()["profile"]["profile_version"] == 2

    # 4. Creator edits / confirms explicit preferences -> preserved across future re-analyses
    patch_res = client.patch(
        "/api/v1/dna",
        json={
            "tone": "Blunt, No-Fluff Builder",
            "brand_rules": ["Never open with rhetorical trivia"],
            "avoid_words": ["game-changer"],
        },
        headers=headers,
    )
    assert patch_res.status_code == 200, patch_res.text
    assert patch_res.json()["tone"] == "Blunt, No-Fluff Builder"
    assert patch_res.json()["field_provenance"]["tone"] == "creator_edited"

    client.post(
        "/api/v1/scripts/upload",
        json={"scripts": [{"source_type": "paste", "raw_text": "Third script testing creator rule preservation across DNA updates."}]},
        headers=headers,
    )
    reanalyze = client.post("/api/v1/dna/analyze", json={"refresh": True}, headers=headers)
    assert reanalyze.status_code == 200
    new_prof = reanalyze.json()["profile"]
    assert new_prof["tone"] == "Blunt, No-Fluff Builder"
    assert new_prof["brand_rules"] == ["Never open with rhetorical trivia"]
    assert new_prof["avoid_words"] == ["game-changer"]

    ws = client.get("/api/v1/workspace/state", headers=headers).json()
    assert ws["dna_status"] == "ready"
    assert ws["dna_version"] == new_prof["profile_version"]


def test_idea_lab_feedback_format_audience_and_user_isolation():
    client = TestClient(app)
    uid_a = "22222222-2222-2222-2222-222222222004"
    uid_b = "22222222-2222-2222-2222-222222222005"
    headers_a = _auth_headers(uid_a)
    headers_b = _auth_headers(uid_b)

    client.post(
        "/api/v1/scripts/upload",
        json={"scripts": [{"source_type": "paste", "raw_text": "My framework for scaling educational YouTube channels through deeper case studies."}]},
        headers=headers_a,
    )
    client.post("/api/v1/dna/analyze", json={"refresh": True}, headers=headers_a)

    aud_res = client.post("/api/v1/audience/analyze", json={"refresh": True}, headers=headers_a)
    assert aud_res.status_code == 200
    assert aud_res.json()["persona"]["is_hypothesis"] is True

    aud_patch = client.patch(
        "/api/v1/audience",
        json={"sophistication_level": "advanced", "pain_points": ["Retention drop-offs after intro"]},
        headers=headers_a,
    )
    assert aud_patch.status_code == 200
    assert aud_patch.json()["is_hypothesis"] is False
    assert aud_patch.json()["sophistication_level"] == "advanced"

    ideas_res = client.post(
        "/api/v1/ideas/generate",
        json={"count": 4, "goal": "authority", "content_style": "long-form"},
        headers=headers_a,
    )
    assert ideas_res.status_code == 200
    ideas = ideas_res.json()["ideas"]
    assert any("long" in i["recommended_format"].lower() or "youtube" in i["recommended_format"].lower() for i in ideas)

    fb_res = client.post(
        f"/api/v1/ideas/{ideas[0]['id']}/feedback",
        json={"idea_id": ideas[0]["id"], "action": "NOT_MY_STYLE", "notes": "Too tactical listicle"},
        headers=headers_a,
    )
    assert fb_res.status_code == 200

    # Cross-user isolation
    assert client.get("/api/v1/ingest/sources", headers=headers_b).json() == []
    assert client.get("/api/v1/dna/latest", headers=headers_b).json()["profile"] is None

    # Database failure surfaces HTTP 503
    InMemorySupabaseClient.fail_on("creator_profiles", "select")
    try:
        err_res = client.get("/api/v1/dna", headers=headers_a)
        assert err_res.status_code == 503
    finally:
        InMemorySupabaseClient.clear_failure()

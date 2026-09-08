"""Production-grade Instagram Creator Intelligence Test Suite.

Verifies end-to-end Instagram-first intelligence pipeline:
- OAuth flow (HMAC state generation, expiry, tamper detection, unconfigured fail-fast)
- Ingestion, cursor pagination, and metric resilience
- Deterministic hook, format, and CTA feature extraction
- Creator-relative median reach baselines and evidence generation
- Closed-loop learning proposals, approval gate, and DNA versioning
- Instagram-native idea and script generation citing evidence
- Strict multi-creator isolation
- Multi-creator differentiated intelligence verification (Creator A vs Creator B)
"""

import time
import base64
import hmac
import hashlib
import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, patch, MagicMock
from uuid import uuid4, UUID

from app.platforms.base import (
    PlatformType,
    ContentType,
    SocialProfile,
    SocialContentItem,
    ContentMetrics,
    PlatformAuthError,
)
from app.platforms.instagram_adapter import InstagramAdapter
from app.api.v1.endpoints.platform_auth import (
    _generate_state_token,
    _validate_state_token,
    _get_state_secret,
)
from app.schemas.dna import CreatorProfileOut
from app.schemas.ideas import IdeaOut
from app.schemas.scripts import ScriptGenerateRequest
from app.services.evidence_engine import EvidenceEngine
from app.services.creator_learning_service import CreatorLearningService
from app.services.idea_intelligence_service import IdeaIntelligenceService
from app.services.scripts_service import ScriptsService
from app.services.sync_service import SyncService


# =====================================================================
# 1. OAUTH FLOW & SECURITY TESTS
# =====================================================================

class TestInstagramOAuthProduction:
    """OAuth security, state lifecycle, and production fail-fast checks."""

    def test_state_token_lifecycle_and_verification(self):
        user_id = uuid4()
        redirect_uri = "https://creatoros.io/callback"
        state = _generate_state_token(user_id, "instagram", redirect_uri)
        assert len(state) > 30

        # Valid state verification
        assert _validate_state_token(state, user_id, "instagram") is True

        # Single-use replay protection: second attempt must fail
        assert _validate_state_token(state, user_id, "instagram") is False

        # Fresh token for mismatch checks
        state2 = _generate_state_token(user_id, "instagram", redirect_uri)

        # User mismatch rejection
        other_user = uuid4()
        assert _validate_state_token(state2, other_user, "instagram") is False

        # Platform mismatch rejection
        state3 = _generate_state_token(user_id, "instagram", redirect_uri)
        assert _validate_state_token(state3, user_id, "youtube") is False

        # Tampered state rejection
        state4 = _generate_state_token(user_id, "instagram", redirect_uri)
        tampered_state = state4[:-4] + "ffff"
        assert _validate_state_token(tampered_state, user_id, "instagram") is False

        # Expired state rejection (cryptographic check)
        old_time = str(int(time.time()) - 700)  # >10 minutes ago
        nonce = "expirednonce123"
        payload = f"{user_id}:instagram:{old_time}:{nonce}"
        sig = hmac.new(_get_state_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
        raw_token = f"{payload}:{sig}"
        expired_state = base64.urlsafe_b64encode(raw_token.encode("utf-8")).decode("utf-8")
        assert _validate_state_token(expired_state, user_id, "instagram") is False

    @pytest.mark.asyncio
    async def test_unconfigured_meta_credentials_fail_fast(self):
        adapter = InstagramAdapter()
        adapter._app_id = ""
        adapter._app_secret = ""
        assert adapter.is_configured is False

        with pytest.raises(PlatformAuthError, match="not configured"):
            adapter.get_authorization_url("https://creatoros.io/callback", "valid_state")

        with pytest.raises(PlatformAuthError, match="not configured"):
            await adapter.handle_callback("code_123", "https://creatoros.io/callback", "valid_state")


# =====================================================================
# 2. INGESTION, PAGINATION, AND METRICS RESILIENCE
# =====================================================================

class TestInstagramIngestionProduction:
    """Tests profile discovery, media listing cursor pagination, and insight parsing."""

    @pytest.mark.asyncio
    async def test_profile_discovery_via_facebook_pages(self):
        adapter = InstagramAdapter()
        adapter._app_id = "meta_app_123"
        adapter._app_secret = "meta_secret_456"

        mock_pages_resp = {
            "data": [
                {
                    "id": "page_999",
                    "name": "Alex Tech Page",
                    "instagram_business_account": {
                        "id": "ig_business_777",
                        "username": "alexchen_ai",
                        "name": "Alex Chen",
                        "profile_picture_url": "https://cdn.instagram.com/pic.jpg",
                        "followers_count": 48500,
                        "media_count": 142,
                        "biography": "Building AI dev tools and breaking down LLMs daily.",
                    }
                }
            ]
        }

        with patch.object(adapter, "_api_get", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_pages_resp
            profile = await adapter.get_profile("valid_token")

            assert profile.platform == PlatformType.INSTAGRAM
            assert profile.platform_account_id == "ig_business_777"
            assert profile.username == "alexchen_ai"
            assert profile.subscriber_count == 48500
            assert profile.raw_data["media_count"] == 142

    @pytest.mark.asyncio
    async def test_media_listing_cursor_pagination_and_tags(self):
        adapter = InstagramAdapter()
        adapter._app_id = "meta_app_123"
        adapter._app_secret = "meta_secret_456"

        page1_resp = {
            "data": [
                {
                    "id": "reel_01",
                    "caption": "Why your LLM apps fail in production? #ai #devtools #software",
                    "media_type": "VIDEO",
                    "media_product_type": "REELS",
                    "permalink": "https://instagram.com/reel/01",
                    "timestamp": "2026-03-01T14:00:00+0000",
                    "like_count": 1200,
                    "comments_count": 180,
                }
            ],
            "paging": {
                "next": "https://graph.facebook.com/v19.0/ig_777/media?after=cursor_page_2"
            }
        }

        with patch.object(adapter, "_api_get", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = page1_resp
            items, next_cursor = await adapter.list_content("token", platform_account_id="ig_777")

            assert len(items) == 1
            assert items[0].content_type == ContentType.REEL
            assert items[0].tags == ["ai", "devtools", "software"]
            assert next_cursor == "https://graph.facebook.com/v19.0/ig_777/media?after=cursor_page_2"

    @pytest.mark.asyncio
    async def test_metrics_retrieval_and_null_differentiation(self):
        adapter = InstagramAdapter()
        adapter._app_id = "meta_app_123"
        adapter._app_secret = "meta_secret_456"

        async def mock_api_router(access_token, url, params=None):
            if url.endswith("/reel_01"):
                return {"id": "reel_01", "media_type": "VIDEO", "like_count": 1200, "comments_count": 180}
            elif url.endswith("/caro_02"):
                return {"id": "caro_02", "media_type": "CAROUSEL_ALBUM", "like_count": 450, "comments_count": 35}
            elif "reel_01/insights" in url:
                return {
                    "data": [
                        {"name": "reach", "values": [{"value": 24000}]},
                        {"name": "saved", "values": [{"value": 1150}]},
                        {"name": "shares", "values": [{"value": 820}]},
                        {"name": "plays", "values": [{"value": 31000}]},
                    ]
                }
            elif "caro_02/insights" in url:
                return {
                    "data": [
                        {"name": "reach", "values": [{"value": 6500}]},
                        {"name": "saved", "values": [{"value": 620}]},
                        {"name": "shares", "values": [{"value": 190}]},
                    ]
                }
            return {"data": []}

        with patch.object(adapter, "_api_get", side_effect=mock_api_router):
            metrics_list = await adapter.get_analytics("token", ["reel_01", "caro_02"])
            assert len(metrics_list) == 2

            reel_m = metrics_list[0]
            assert reel_m.reach == 24000
            assert reel_m.views == 31000  # plays mapped to views
            assert reel_m.saves == 1150
            assert reel_m.shares == 820
            assert reel_m.likes == 1200

            caro_m = metrics_list[1]
            assert caro_m.reach == 6500
            assert caro_m.views is None  # Carousels do not have plays/views in IG Graph API -> must be None, NOT 0
            assert caro_m.saves == 620
            assert caro_m.shares == 190


# =====================================================================
# 3. DETERMINISTIC FEATURE & EVIDENCE EXTRACTION
# =====================================================================

class TestDeterministicIntelligenceEngine:
    """Verifies deterministic hook, format, and creator-relative evidence extraction."""

    def test_hook_classification_matrix(self):
        engine = EvidenceEngine()

        # Question hook
        h1 = engine.extract_features(caption="Why are senior engineers abandoning microservices in 2026?")
        assert h1["hook_type"] == "QUESTION"

        # Contrarian hook
        h2 = engine.extract_features(caption="Stop writing unit tests for CRUD apps. It's a waste of time.")
        assert h2["hook_type"] == "CONTRARIAN"

        # Curiosity gap
        h3 = engine.extract_features(caption="The secret truth about Meta's open source models nobody talks about")
        assert h3["hook_type"] == "CURIOSITY_GAP"

        # How-to
        h4 = engine.extract_features(caption="How to build a local vector database in Python step by step")
        assert h4["hook_type"] == "HOW_TO"

        # List
        h5 = engine.extract_features(caption="Top 5 open-source AI tools every developer needs today")
        assert h5["hook_type"] == "LIST"

        # Personal experience
        h6 = engine.extract_features(caption="I spent 6 months testing every coding agent. Here is what happened.")
        assert h6["hook_type"] == "PERSONAL_EXPERIENCE"

        # Problem
        h7 = engine.extract_features(caption="The problem with modern frontend frameworks is unmaintainable bloat")
        assert h7["hook_type"] == "PROBLEM"

        # Promise
        h8 = engine.extract_features(caption="This simple caching pattern will double your API response speed")
        assert h8["hook_type"] == "PROMISE"

    def test_cta_and_format_extraction(self):
        engine = EvidenceEngine()
        res = engine.extract_features(
            caption="Save this checklist for your next system design interview! #systemdesign #coding",
            content_type="carousel",
            duration_seconds=None,
        )
        assert res["format"] == "Carousel"
        assert res["cta_type"] == "SAVE"
        assert "systemdesign" in res["hashtags"]

    def test_creator_relative_reach_evidence_calculation(self):
        engine = EvidenceEngine()
        baseline = {
            "median_reach": 8000.0,
            "median_views": 10000.0,
            "median_engagement_rate": 0.05,
            "median_saves": 200.0,
            "median_shares": 100.0,
        }

        # Outperforming post: Reach = 24,000 (3.0x median reach)
        snapshot = {
            "reach": 24000,
            "views": 30000,
            "likes": 1200,
            "comments": 200,
            "saves": 900,
            "shares": 450,
            "user_id": str(uuid4()),
        }
        content = {
            "id": str(uuid4()),
            "title": "Why Python is eating AI",
            "caption": "Why is everyone quitting LangChain? #ai #python",
            "content_type": "reel",
            "duration_seconds": 45,
        }

        evidence = engine.evaluate_snapshot(snapshot, baseline, content)
        assert len(evidence) > 0
        reach_ev = next((e for e in evidence if e["metric"] == "reach"), None)
        assert reach_ev is not None
        assert reach_ev["metric_value"] == 24000.0
        assert reach_ev["baseline_value"] == 8000.0
        assert reach_ev["comparison_value"] == 3.0  # 3.0x baseline
        assert reach_ev["relative_delta"] == 2.0     # +200% lift


# =====================================================================
# 4. CLOSED-LOOP LEARNING, DECAY, AND DNA VERSIONING
# =====================================================================

class TestClosedLoopLearningAndDNA:
    """Verifies that evidence updates patterns, triggers proposals, and persists DNA versions."""

    @pytest.mark.asyncio
    async def test_proposal_approval_persists_and_versions_dna(self):
        mock_proposal_repo = MagicMock()
        mock_profiles_repo = MagicMock()
        service = CreatorLearningService(
            proposal_repo=mock_proposal_repo,
            profiles_repo=mock_profiles_repo,
        )

        user_id = uuid4()
        proposal_id = uuid4()

        approved_proposal_data = {
            "id": str(proposal_id),
            "user_id": str(user_id),
            "proposal_text": "CreatorOS detected that Question Hooks is outperforming your median baseline by +120% reach.",
            "status": "APPROVED",
            "evidence_summary": {
                "pattern_key": "hook:question",
                "direction": "POSITIVE",
                "strength": 2.2,
                "confidence": 0.85,
                "statement": "Question hooks consistently drive 2.2x reach lift",
            },
        }

        initial_profile = CreatorProfileOut(
            id=uuid4(),
            user_id=user_id,
            tone="Technical",
            hook_style="Statement",
            hook_style_patterns=["Statement"],
            pacing="Fast",
            cta_style="Comment",
            content_pillars=["AI Tools"],
            strategic_strengths=["Clear explanations"],
            opportunity_gaps=["Format diversification"],
            creator_rules_summary=["Focus on developer tooling"],
            confidence_score=70,
            profile_version=1,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        updated_profile = initial_profile.model_copy()
        updated_profile.profile_version = 2
        updated_profile.confidence_score = 85
        updated_profile.hook_style_patterns = ["Statement", "Question"]

        mock_proposal_repo.approve = AsyncMock(return_value=approved_proposal_data)
        mock_profiles_repo.get_by_user = AsyncMock(return_value=initial_profile)
        mock_profiles_repo.save_new_version = AsyncMock(return_value=updated_profile)

        result = await service.approve_proposal(user_id=user_id, proposal_id=proposal_id)

        assert result is not None
        assert result["proposal"]["status"] == "APPROVED"
        assert result["new_version"] == 2
        assert "Question" in result["updated_profile"].hook_style_patterns
        assert result["updated_profile"].confidence_score == 85


# =====================================================================
# 5. INSTAGRAM SCRIPT STUDIO & IDEA GENERATION CITING EVIDENCE
# =====================================================================

class TestInstagramIdeaAndScriptGeneration:
    """Verifies that generated ideas and scripts consume Instagram evidence and conform to native formats."""

    def test_idea_generation_with_deterministic_evidence(self):
        idea_service = IdeaIntelligenceService()
        user_id = uuid4()

        context = {
            "creator_profile": {
                "niche": "AI Tools & Developer Productivity",
                "tone": "Direct, authoritative, senior engineer",
                "hook_style": "Question",
                "content_pillars": ["Local LLMs", "Python AI", "System Design"],
                "avoid_words": ["gamechanger", "revolutionize"],
            },
            "winning_patterns": [
                {
                    "pattern_key": "topic:Local_LLMs",
                    "direction": "POSITIVE",
                    "statement": "+140% median reach lift across 8 posts",
                    "confidence_score": 0.88,
                },
                {
                    "pattern_key": "hook:question",
                    "direction": "POSITIVE",
                    "statement": "+85% saves lift when starting with a question",
                    "confidence_score": 0.82,
                },
            ],
            "negative_patterns": [
                {
                    "pattern_key": "topic:Generic_Motivation",
                    "direction": "NEGATIVE",
                    "statement": "-45% below baseline reach",
                }
            ],
            "recent_titles": ["LangChain vs Raw Python"],
            "preferred_platform": "Instagram",
            "preferred_goal": "Growth",
        }

        opportunities = idea_service.generate_opportunities(context)
        assert len(opportunities) >= 2
        types = {o["type"] for o in opportunities}
        assert "WINNING_TOPIC_EXPANSION" in types
        assert "WEAK_PATTERN_AVOIDANCE" in types

        # Deterministic synthesis
        ideas = idea_service._synthesize_ideas_deterministically(user_id, context, opportunities, count=6)
        assert len(ideas) >= 1
        top_idea = ideas[0]
        assert "Local LLMs" in top_idea.topic_title or "Local LLMs" in top_idea.hook_angle
        assert top_idea.recommended_format in ("Reel", "Carousel")
        assert "Instagram" in top_idea.creator_alignment_rationale
        assert len(top_idea.supporting_evidence) > 0

    def test_script_studio_generates_6_part_instagram_reel(self):
        scripts_svc = ScriptsService(
            scripts_repo=MagicMock(),
            creator_profiles_repo=MagicMock(),
            ideas_repo=MagicMock(),
            generated_scripts_repo=MagicMock(),
        )

        profile = CreatorProfileOut(
            id=uuid4(),
            user_id=uuid4(),
            tone="Analytical",
            hook_style="Question",
            hook_style_patterns=["Question"],
            pacing="Fast",
            cta_style="Comment",
            content_pillars=["Local LLMs", "Backend"],
            strategic_strengths=["Direct code examples"],
            opportunity_gaps=["Reels testing"],
            creator_rules_summary=["Focus on senior developers"],
            confidence_score=90,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        idea = IdeaOut(
            id=uuid4(),
            user_id=uuid4(),
            topic_title="3 Local LLM Mistakes Destroying Your RAM",
            hook_angle="Why does your local LLM eat 32GB of RAM on simple tasks?",
            why_fits_dna="8 posts show 2.4x median reach",
            creator_alignment_rationale="Matches Instagram Reel format with Question hook",
            recommended_format="Reel",
            category="Authority",
            strategic_goal="Growth",
            strategic_value_score=92,
            supporting_evidence=[{"metric": "reach", "strength": 2.4}],
            created_at=datetime.now(timezone.utc),
        )

        request = ScriptGenerateRequest(
            idea_id=idea.id,
            selected_format="short-form",
        )

        hook, body, cta, structure = scripts_svc.generate_short_form_script(profile, idea, request)

        # Assert 6-part Reel Architecture: Hook -> Context -> Value -> Proof -> Payoff -> CTA
        assert "hook" in structure
        assert "context" in structure
        assert "value" in structure
        assert "proof" in structure
        assert "payoff" in structure
        assert "cta" in structure
        assert "visual_direction" in structure
        assert any("kinetic captions" in vd for vd in structure["visual_direction"])

    def test_script_studio_generates_7_slide_carousel(self):
        scripts_svc = ScriptsService(
            scripts_repo=MagicMock(),
            creator_profiles_repo=MagicMock(),
            ideas_repo=MagicMock(),
            generated_scripts_repo=MagicMock(),
        )

        profile = CreatorProfileOut(
            id=uuid4(),
            user_id=uuid4(),
            tone="Technical",
            hook_style="List",
            hook_style_patterns=["List"],
            pacing="Methodical",
            cta_style="Save",
            content_pillars=["RAG Systems"],
            strategic_strengths=["Architecture diagrams"],
            opportunity_gaps=["Short form video"],
            creator_rules_summary=["Focus on scalability"],
            confidence_score=85,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        idea = IdeaOut(
            id=uuid4(),
            user_id=uuid4(),
            topic_title="Production RAG Blueprint",
            hook_angle="Save this carousel before designing your next vector pipeline",
            why_fits_dna="Carousels drive 3.1x more saves",
            creator_alignment_rationale="Matches Instagram Carousel format with List hook",
            recommended_format="Carousel",
            category="Authority",
            strategic_goal="Authority",
            strategic_value_score=88,
            supporting_evidence=[{"metric": "saves", "strength": 3.1}],
            created_at=datetime.now(timezone.utc),
        )

        request = ScriptGenerateRequest(
            idea_id=idea.id,
            selected_format="carousel",
        )

        hook, body, cta, structure = scripts_svc.generate_carousel_script(profile, idea, request)

        assert "slides" in structure
        assert len(structure["slides"]) == 7
        assert "Slide 1: Bold Cover Hook" in structure["slides"][0]
        assert "Slide 7: Save & Share CTA" in structure["slides"][6]


# =====================================================================
# 6. MULTI-CREATOR ISOLATION & DIRECT ID MANIPULATION CHECKS
# =====================================================================

class TestMultiCreatorSecurityIsolation:
    """Verifies Creator A cannot view, sync, or modify Creator B's assets."""

    @pytest.mark.asyncio
    async def test_cross_creator_data_access_prevention(self):
        mock_accounts_repo = MagicMock()
        sync_svc = SyncService(accounts_repo=mock_accounts_repo)

        attacker_user_id = uuid4()

        # When attacker calls sync_account with their own user_id, accounts_repo looks up
        # accounts for attacker_user_id. Since the account belongs to creator A, it returns None.
        mock_accounts_repo.get_account = AsyncMock(return_value=None)

        result = await sync_svc.sync_account(
            user_id=attacker_user_id,
            platform="instagram",
        )

        assert result["status"] == "error"
        assert any("No instagram account connected" in err for err in result["errors"])


# =====================================================================
# 7. TWO-CREATOR REAL DIFFERENTIATION VERIFICATION
# =====================================================================

class TestTwoCreatorDifferentiationVerification:
    """Validates that Creator A (AI Developer) and Creator B (Fitness Coach)

    receive completely differentiated baselines, patterns, evidence, and recommendations.
    """

    def test_creator_a_vs_creator_b_pipeline_differentiation(self):
        engine = EvidenceEngine()
        idea_service = IdeaIntelligenceService()

        user_a = uuid4()
        user_b = uuid4()

        # -------------------------------------------------------------
        # CREATOR A: Alex Chen (AI & Developer Tools)
        # -------------------------------------------------------------
        alex_baseline = {
            "median_reach": 10000.0,
            "median_views": 14000.0,
            "median_engagement_rate": 0.06,
            "median_saves": 400.0,
            "median_shares": 250.0,
        }
        alex_posts = [
            {
                "snapshot": {"reach": 28000, "views": 36000, "likes": 1800, "comments": 290, "saves": 1400, "shares": 800, "user_id": str(user_a)},
                "content": {"id": str(uuid4()), "title": "LangChain vs Raw Python", "caption": "Why is everyone quitting LangChain for raw Python? #ai #python #developer", "content_type": "reel", "duration_seconds": 42},
            },
            {
                "snapshot": {"reach": 26000, "views": 32000, "likes": 1600, "comments": 240, "saves": 1200, "shares": 750, "user_id": str(user_a)},
                "content": {"id": str(uuid4()), "title": "Local LLMs in 2026", "caption": "Can small local LLMs actually replace OpenAI in 2026? #localllm #ai", "content_type": "reel", "duration_seconds": 38},
            },
            {
                "snapshot": {"reach": 6000, "views": 8000, "likes": 300, "comments": 20, "saves": 50, "shares": 20, "user_id": str(user_a)},
                "content": {"id": str(uuid4()), "title": "Daily Motivation", "caption": "Work hard every day and you will achieve greatness! #motivation #success", "content_type": "post", "duration_seconds": 0},
            },
        ]

        alex_evidence_list = []
        for p in alex_posts:
            ev = engine.evaluate_snapshot(p["snapshot"], alex_baseline, p["content"])
            alex_evidence_list.extend(ev)

        # Assert Alex's top patterns are Question Hooks & AI Tools
        alex_reach_ev = [e for e in alex_evidence_list if e["metric"] == "reach"]
        alex_high_reach = [e for e in alex_reach_ev if e["relative_delta"] >= 1.5]
        assert len(alex_high_reach) == 2
        # Lift is +160% to +180% (2.6x to 2.8x)
        assert all(e["comparison_value"] >= 2.5 for e in alex_high_reach)

        alex_context = {
            "creator_profile": {
                "niche": "AI Engineering",
                "tone": "Technical Senior Engineer",
                "hook_style": "Question",
                "content_pillars": ["Local LLMs", "Python DevTools"],
                "avoid_words": [],
            },
            "winning_patterns": [
                {"pattern_key": "topic:Local_LLMs", "direction": "POSITIVE", "statement": "+180% reach lift", "confidence_score": 0.9},
                {"pattern_key": "hook:question", "direction": "POSITIVE", "statement": "2.8x baseline reach", "confidence_score": 0.88},
            ],
            "negative_patterns": [
                {"pattern_key": "topic:Generic_Motivation", "direction": "NEGATIVE", "statement": "Underperformed"}
            ],
            "recent_titles": ["LangChain Breakdown"],
            "preferred_platform": "Instagram",
            "preferred_goal": "Growth",
        }
        alex_opps = idea_service.generate_opportunities(alex_context)
        alex_ideas = idea_service._synthesize_ideas_deterministically(user_a, alex_context, alex_opps, count=4)

        # -------------------------------------------------------------
        # CREATOR B: Maya Patel (Fitness & Nutrition Coach)
        # -------------------------------------------------------------
        maya_baseline = {
            "median_reach": 4000.0,
            "median_views": 5200.0,
            "median_engagement_rate": 0.08,
            "median_saves": 500.0,
            "median_shares": 150.0,
        }
        maya_posts = [
            {
                "snapshot": {"reach": 12500, "views": 0, "likes": 950, "comments": 140, "saves": 2100, "shares": 650, "user_id": str(user_b)},
                "content": {"id": str(uuid4()), "title": "Calories Story", "caption": "The day I stopped counting calories and lost 15lbs permanently. #nutrition #fatloss #fitness", "content_type": "carousel", "duration_seconds": 0},
            },
            {
                "snapshot": {"reach": 11000, "views": 0, "likes": 880, "comments": 110, "saves": 1850, "shares": 520, "user_id": str(user_b)},
                "content": {"id": str(uuid4()), "title": "Breakfast Swaps", "caption": "Top 7 high-protein breakfast swaps for busy mornings. #mealprep #healthyfood", "content_type": "carousel", "duration_seconds": 0},
            },
            {
                "snapshot": {"reach": 2200, "views": 2900, "likes": 120, "comments": 15, "saves": 40, "shares": 10, "user_id": str(user_b)},
                "content": {"id": str(uuid4()), "title": "Monday Motivation", "caption": "Happy Monday team, let's crush our goals! #motivation", "content_type": "post", "duration_seconds": 0},
            },
        ]

        maya_evidence_list = []
        for p in maya_posts:
            ev = engine.evaluate_snapshot(p["snapshot"], maya_baseline, p["content"])
            maya_evidence_list.extend(ev)

        # Assert Maya's top patterns are Carousel format & Story/List hooks
        maya_reach_ev = [e for e in maya_evidence_list if e["metric"] == "reach"]
        maya_high_reach = [e for e in maya_reach_ev if e["relative_delta"] >= 1.5]
        assert len(maya_high_reach) == 2
        # Lift is +175% to +212% (2.75x to 3.12x)
        assert all(e["comparison_value"] >= 2.5 for e in maya_high_reach)

        maya_context = {
            "creator_profile": {
                "niche": "Fitness & Nutrition",
                "tone": "Empathetic, actionable coach",
                "hook_style": "List",
                "content_pillars": ["High-Protein Meal Prep", "Fat Loss Blueprint"],
                "avoid_words": [],
            },
            "winning_patterns": [
                {"pattern_key": "topic:High-Protein_Meal_Prep", "direction": "POSITIVE", "statement": "+190% reach lift", "confidence_score": 0.92},
                {"pattern_key": "hook:list", "direction": "POSITIVE", "statement": "3.1x baseline saves", "confidence_score": 0.89},
            ],
            "negative_patterns": [
                {"pattern_key": "topic:Generic_Motivation", "direction": "NEGATIVE", "statement": "Underperformed"}
            ],
            "recent_titles": ["Breakfast Swaps"],
            "preferred_platform": "Instagram",
            "preferred_goal": "Authority",
        }
        maya_opps = idea_service.generate_opportunities(maya_context)
        maya_ideas = idea_service._synthesize_ideas_deterministically(user_b, maya_context, maya_opps, count=4)

        # -------------------------------------------------------------
        # DIFFERENTIATION ASSERTIONS
        # -------------------------------------------------------------
        top_alex = alex_ideas[0]
        top_maya = maya_ideas[0]

        # 1. Niches & Topics are distinct
        assert "Local LLMs" in top_alex.topic_title or "Local LLMs" in top_alex.hook_angle
        assert "High-Protein" in top_maya.topic_title or "Meal Prep" in top_maya.topic_title

        # 2. Hooks and Angles are distinct
        assert "question" in top_alex.creator_alignment_rationale.lower() or "?" in top_alex.hook_angle
        assert "list" in top_maya.creator_alignment_rationale.lower() or "save" in top_maya.hook_angle.lower() or "step" in top_maya.hook_angle.lower() or "routine" in top_maya.hook_angle.lower()

        # 3. Cross-contamination check: Zero AI terms in Maya's output, zero fitness in Alex's
        alex_text = f"{top_alex.topic_title} {top_alex.hook_angle} {top_alex.why_fits_dna}".lower()
        maya_text = f"{top_maya.topic_title} {top_maya.hook_angle} {top_maya.why_fits_dna}".lower()

        assert "nutrition" not in alex_text
        assert "protein" not in alex_text
        assert "meal prep" not in alex_text
        assert "llm" not in maya_text
        assert "developer" not in maya_text
        assert "python" not in maya_text

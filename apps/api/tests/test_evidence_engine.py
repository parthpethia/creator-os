import pytest
from uuid import uuid4
from datetime import datetime, timezone

from app.services.evidence_engine import EvidenceEngine


@pytest.mark.asyncio
async def test_feature_extraction():
    # 1. Question hook
    f1 = EvidenceEngine.extract_features(
        title="Why most SaaS founders fail in their first year",
        caption="A breakdown of recurring errors",
        duration_seconds=45,
    )
    assert f1["hook_type"] == "QUESTION"
    assert f1["format"] == "short-form"
    assert f1["duration_bucket"] == "30-45s"
    assert "saas" in f1["topic"] or "founders" in f1["topic"]

    # 2. Contrarian hook
    f2 = EvidenceEngine.extract_features(
        title="Stop doing daily standups—here is why",
        duration_seconds=120,
    )
    assert f2["hook_type"] == "CONTRARIAN"
    assert f2["format"] == "long-form"
    assert f2["duration_bucket"] == ">90s"

    # 3. Story hook
    f3 = EvidenceEngine.extract_features(
        title="How I went from 0 to 100k subscribers in 6 months",
        duration_seconds=55,
    )
    assert f3["hook_type"] == "STORY"
    assert f3["format"] == "short-form"
    assert f3["duration_bucket"] == "45-60s"

    # 4. Problem hook
    f4 = EvidenceEngine.extract_features(
        title="The problem with modern microservices",
        duration_seconds=25,
    )
    assert f4["hook_type"] == "PROBLEM"
    assert f4["duration_bucket"] == "<30s"


@pytest.mark.asyncio
async def test_evaluate_snapshot_relative_to_baseline():
    engine = EvidenceEngine()
    user_id = uuid4()
    content_id = uuid4()

    baseline = {
        "median_views": 10000.0,
        "median_retention": 50.0,
        "median_engagement_rate": 4.0,
        "sample_size": 10,
    }

    snapshot = {
        "user_id": str(user_id),
        "social_content_id": str(content_id),
        "views": 25000,           # 2.5x baseline
        "avg_view_percentage": 65.0, # +15 percentage points
        "engagement_rate": 6.0,
        "platform": "youtube",
    }

    content = {
        "id": str(content_id),
        "user_id": str(user_id),
        "title": "Why you should never rewrite your app from scratch",
        "duration_seconds": 42,
        "platform": "youtube",
    }

    evidence_items = engine.evaluate_snapshot(snapshot=snapshot, baseline=baseline, content=content)
    assert len(evidence_items) == 3

    # Check views evidence
    views_ev = next(e for e in evidence_items if e["metric"] == "views")
    assert views_ev["metric_value"] == 25000.0
    assert views_ev["baseline_value"] == 10000.0
    assert views_ev["comparison_value"] == 2.5
    assert views_ev["relative_delta"] == 1.5

    # Check retention evidence
    ret_ev = next(e for e in evidence_items if e["metric"] == "retention")
    assert ret_ev["metric_value"] == 65.0
    assert ret_ev["comparison_value"] == 15.0  # +15 points


@pytest.mark.asyncio
async def test_missing_metrics_do_not_distort_evaluation():
    engine = EvidenceEngine()
    user_id = uuid4()
    content_id = uuid4()

    baseline = {
        "median_views": 10000.0,
        "median_retention": 50.0,
        "sample_size": 5,
    }

    # Snapshot where retention and engagement are missing (None)
    snapshot = {
        "user_id": str(user_id),
        "social_content_id": str(content_id),
        "views": 15000,
        "avg_view_percentage": None,  # Not reported
        "engagement_rate": None,      # Not reported
        "platform": "youtube",
    }

    content = {
        "id": str(content_id),
        "user_id": str(user_id),
        "title": "Quick update on the project",
        "duration_seconds": 30,
        "platform": "youtube",
    }

    evidence_items = engine.evaluate_snapshot(snapshot=snapshot, baseline=baseline, content=content)
    # Only views should be generated; None metrics must NOT become 0.0
    assert len(evidence_items) == 1
    assert evidence_items[0]["metric"] == "views"
    assert evidence_items[0]["relative_delta"] == 0.5

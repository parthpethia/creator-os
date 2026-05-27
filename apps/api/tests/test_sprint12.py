"""Sprint 12: external learning and outcome-grounded reinforcement."""
from uuid import UUID, uuid4

from app.agents.audience.intelligence import get_audience_intelligence
from app.agents.creator_intelligence.profiles import get_creator_intelligence
from app.agents.feedback.ingestion import get_feedback_ingestion
from app.agents.feedback.publishing import get_publishing_pipeline
from app.agents.feedback.schemas import IngestPayload, Platform
from app.agents.optimization.outcome_reinforcement import get_outcome_reinforcement
from app.agents.optimization.strategy_evolution import get_strategy_evolution
from app.agents.shared.evaluation.calibration import get_real_world_evaluator


def test_metrics_ingestion_tiktok():
    run_id = uuid4()
    creator_id = uuid4()
    result = get_feedback_ingestion().ingest(
        IngestPayload(
            platform=Platform.TIKTOK,
            workflow_run_id=run_id,
            creator_id=creator_id,
            metrics={
                "views": 10_000,
                "impressions": 12_000,
                "shares": 120,
                "comments": 80,
                "average_watch_time_pct": 55,
            },
            retention_curve=[1.0, 0.9, 0.75, 0.6, 0.5],
        )
    )
    assert result["status"] == "ingested"
    assert result["content_outcome_id"]
    outcome = get_publishing_pipeline().get(UUID(result["content_outcome_id"]))
    assert outcome is not None
    assert outcome.actual_engagement.get("views") == 10_000


def test_creator_and_audience_profiles_update():
    creator_id = uuid4()
    get_feedback_ingestion().ingest(
        IngestPayload(
            platform=Platform.MANUAL,
            creator_id=creator_id,
            creator_feedback={"rating": 4.5, "edit_count": 1},
        )
    )
    profile = get_creator_intelligence().get(creator_id)
    assert profile is not None
    assert profile.preferences.get("avg_creator_rating") is not None
    insights = get_audience_intelligence().insights(creator_id)
    assert insights.get("profile")


def test_evaluator_calibration():
    run_id = uuid4()
    pipeline = get_publishing_pipeline()
    outcome = pipeline.register_generated(
        workflow_run_id=run_id,
        creator_id=uuid4(),
        predicted={"engagement_score": 0.8, "overall_score": 0.75},
    )
    outcome.actual_engagement = {"score": 0.55}
    report_before = get_real_world_evaluator().accuracy_report()
    get_real_world_evaluator().record_actual(outcome)
    report_after = get_real_world_evaluator().accuracy_report()
    assert report_after["sample_size"] >= report_before["sample_size"] + 1


def test_outcome_reinforcement_delayed():
    metrics_payload = IngestPayload(
        platform=Platform.YOUTUBE_SHORTS,
        workflow_run_id=uuid4(),
        metrics={"views": 5000, "comments": 40},
    )
    from app.agents.feedback.adapters import get_adapter

    normalized = get_adapter(Platform.YOUTUBE_SHORTS).normalize(metrics_payload)
    outcome_id = uuid4()
    pending = get_outcome_reinforcement().apply_external_metrics(
        normalized, outcome_id=outcome_id, delay_hours=0.001
    )
    assert pending["status"] == "delayed"
    processed = get_outcome_reinforcement().process_delayed_rewards()
    assert processed["processed"] >= 0


def test_strategy_evolution_safety():
    result = get_strategy_evolution().evolve_from_outcomes(auto_challenger=False)
    assert "evolved" in result
    gens = get_strategy_evolution().list_generations(limit=5)
    assert isinstance(gens, list)


def test_business_intelligence_dashboard():
    from app.agents.analytics.business_intelligence import get_business_intelligence

    dash = get_business_intelligence().dashboard()
    assert "prediction_accuracy" in dash
    assert "strategy_effectiveness" in dash

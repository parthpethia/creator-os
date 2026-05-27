"""Sprint 11 integration tests."""
from uuid import UUID, uuid4

from app.agents.knowledge.graph import get_knowledge_graph
from app.agents.optimization.experiments import get_experiment_manager
from app.agents.optimization.reinforcement import get_reinforcement_engine
from app.agents.optimization.scoring import score_execution
from app.agents.optimization.strategy_engine import get_strategy_engine

def test_strategy_ranking_and_evolution():
    engine = get_strategy_engine()
    ranked = engine.rank_strategies()
    assert ranked
    top_id = ranked[0]["strategy_id"]
    breakdown = score_execution(
        outcome="SUCCEEDED",
        overall_score=0.9,
        revision_count=0,
        cost_usd=0.05,
        duration_ms=30_000,
    )
    updated = engine.record_outcome(UUID(top_id), breakdown)
    assert updated is not None
    assert updated.sample_size >= 1


def test_reinforcement_reward():
    breakdown = score_execution(
        outcome="SUCCEEDED",
        overall_score=0.85,
        revision_count=1,
        cost_usd=0.1,
        duration_ms=60_000,
        approval_decision="APPROVED",
    )
    reward, penalty, confidence = get_reinforcement_engine().compute_reward(breakdown)
    assert reward > 0.5
    assert penalty >= 0
    assert 0 < confidence <= 1


def test_experiment_start_and_assignment():
    engine = get_strategy_engine()
    strategies = engine.list_strategies()
    baseline_id = UUID(strategies[0]["id"])
    exp = get_experiment_manager().start(
        name="test-ab",
        baseline_strategy_id=baseline_id,
        rollout_percent=0.5,
        min_sample_size=2,
    )
    assert exp.status.value == "running"
    assignment = get_experiment_manager().assign_for_context({"creator_id": str(uuid4())})
    assert assignment is not None
    assert assignment["arm"] in ("baseline", "challenger")


def test_knowledge_graph_links():
    graph = get_knowledge_graph()
    wf = uuid4()
    strat = uuid4()
    graph.record_workflow_outcome(
        workflow_id=wf,
        strategy_id=strat,
        outcome="SUCCEEDED",
        score=0.88,
        creator_id=uuid4(),
        tool_names=["trend_lookup"],
    )
    sub = graph.traverse("workflow", str(wf), max_depth=2)
    assert sub["edges"]


def test_strategy_optimize_endpoint_shape():
    engine = get_strategy_engine()
    result = engine.optimize(auto_evolve=False)
    assert "rankings" in result
    assert "recommendations" in result

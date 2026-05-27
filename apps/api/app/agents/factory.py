from functools import lru_cache

from app.agents.orchestration.router import AgentRouter
from app.agents.orchestration.planner import WorkflowPlanner
from app.agents.orchestration.orchestrator import OrchestratorEngine
from app.agents.strategist import StrategistAgent
from app.agents.trend_analyst import TrendAnalystAgent
from app.agents.scriptwriter import ScriptwriterAgent
from app.agents.reviewer import QualityReviewAgent
from app.agents.memory_agent import MemoryManagerAgent
from app.agents.executor import ExecutionAgent


@lru_cache
def get_agent_router() -> AgentRouter:
    router = AgentRouter()
    router.register("strategist", StrategistAgent())
    router.register("trend_analyst", TrendAnalystAgent())
    router.register("scriptwriter", ScriptwriterAgent())
    router.register("reviewer", QualityReviewAgent())
    router.register("memory_agent", MemoryManagerAgent())
    router.register("executor", ExecutionAgent())
    return router


@lru_cache
def get_orchestrator() -> OrchestratorEngine:
    router = get_agent_router()
    planner = WorkflowPlanner()
    return OrchestratorEngine(router=router, planner=planner)

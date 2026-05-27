import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class AgentInput(BaseModel):
    goal: str
    context: dict[str, Any] = {}
    creator_id: UUID | None = None
    workflow_run_id: UUID | None = None
    parent_task_id: UUID | None = None
    max_retries: int = 3
    timeout_seconds: int = 300


class AgentOutput(BaseModel):
    agent_id: str
    task_id: UUID
    status: str
    result: dict[str, Any] = {}
    confidence_score: float = 0.0
    reasoning_trace: list[str] = []
    token_usage: dict[str, int] = {}
    duration_ms: float = 0.0
    retries_used: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ThinkResult(BaseModel):
    thoughts: list[str]
    next_action: str
    confidence: float


class PlanResult(BaseModel):
    steps: list[dict[str, Any]]
    estimated_complexity: str  # low, medium, high
    dependencies: list[str] = []


class BaseAgent(ABC):
    agent_id: str
    role: str
    description: str
    tools: list[str]
    max_retries: int

    def __init__(
        self,
        agent_id: str,
        role: str,
        description: str,
        tools: list[str] | None = None,
        max_retries: int = 3,
    ):
        self.agent_id = agent_id
        self.role = role
        self.description = description
        self.tools = tools or []
        self.max_retries = max_retries
        self._execution_log: list[dict[str, Any]] = []

    @abstractmethod
    async def think(self, input: AgentInput) -> ThinkResult:
        """Reason about the goal and decide next action."""
        ...

    @abstractmethod
    async def plan(self, input: AgentInput) -> PlanResult:
        """Break goal into structured steps."""
        ...

    @abstractmethod
    async def act(self, input: AgentInput, plan: PlanResult) -> dict[str, Any]:
        """Execute the plan using tools and services."""
        ...

    async def reflect(self, input: AgentInput, result: dict[str, Any]) -> dict[str, Any]:
        """Self-critique the output. Default passes through."""
        return {"approved": True, "result": result, "feedback": None}

    async def evaluate(self, result: dict[str, Any]) -> float:
        """Score the quality of the output (0.0-1.0). Default returns 0.8."""
        return 0.8

    async def retry(
        self, input: AgentInput, previous_result: dict[str, Any], feedback: str
    ) -> dict[str, Any]:
        """Re-execute with feedback from reflection/evaluation."""
        plan = await self.plan(input)
        return await self.act(input, plan)

    async def finalize(self, result: dict[str, Any], confidence: float) -> AgentOutput:
        """Package final output."""
        return AgentOutput(
            agent_id=self.agent_id,
            task_id=uuid4(),
            status="SUCCEEDED",
            result=result,
            confidence_score=confidence,
            reasoning_trace=[log.get("step", "") for log in self._execution_log],
        )

    async def execute(self, input: AgentInput) -> AgentOutput:
        """Full loop: think -> plan -> act -> reflect -> evaluate -> finalize (with retries)."""
        start = time.perf_counter()
        retries = 0

        self._execution_log = []
        self._log("start", {"goal": input.goal})

        think_result = await self.think(input)
        self._log("think", {"thoughts": think_result.thoughts, "confidence": think_result.confidence})

        plan_result = await self.plan(input)
        self._log("plan", {"steps": len(plan_result.steps), "complexity": plan_result.estimated_complexity})

        result = await self.act(input, plan_result)
        self._log("act", {"result_keys": list(result.keys())})

        while retries < self.max_retries:
            reflection = await self.reflect(input, result)
            self._log("reflect", {"approved": reflection["approved"]})

            if reflection["approved"]:
                break

            retries += 1
            result = await self.retry(input, result, reflection.get("feedback", ""))
            self._log("retry", {"attempt": retries})

        confidence = await self.evaluate(result)
        self._log("evaluate", {"confidence": confidence})

        output = await self.finalize(result, confidence)
        output.duration_ms = (time.perf_counter() - start) * 1000
        output.retries_used = retries
        return output

    def _log(self, step: str, data: dict[str, Any]) -> None:
        self._execution_log.append({
            "step": step,
            "data": data,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

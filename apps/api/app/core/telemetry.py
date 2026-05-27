import logging
import time
from typing import Any
from uuid import UUID
from datetime import datetime, timezone
from contextlib import contextmanager

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.trace import StatusCode

logger = logging.getLogger("agents.telemetry")

_tracer_provider: TracerProvider | None = None


def setup_telemetry(service_name: str = "creator-os-agents") -> None:
    global _tracer_provider
    resource = Resource.create({"service.name": service_name})
    _tracer_provider = TracerProvider(resource=resource)

    processor = BatchSpanProcessor(ConsoleSpanExporter())
    _tracer_provider.add_span_processor(processor)
    trace.set_tracer_provider(_tracer_provider)


def get_tracer(name: str = "agents") -> trace.Tracer:
    return trace.get_tracer(name)


class AgentTelemetry:
    """Structured telemetry for agent operations."""

    def __init__(self, agent_id: str, workflow_id: UUID | None = None):
        self.agent_id = agent_id
        self.workflow_id = workflow_id
        self._tracer = get_tracer(f"agent.{agent_id}")
        self._metrics: list[dict[str, Any]] = []

    @contextmanager
    def span(self, operation: str, attributes: dict[str, Any] | None = None):
        with self._tracer.start_as_current_span(
            f"{self.agent_id}.{operation}",
            attributes={
                "agent.id": self.agent_id,
                "workflow.id": str(self.workflow_id) if self.workflow_id else "",
                **(attributes or {}),
            },
        ) as span:
            start = time.time()
            try:
                yield span
                span.set_status(StatusCode.OK)
            except Exception as e:
                span.set_status(StatusCode.ERROR, str(e))
                span.record_exception(e)
                raise
            finally:
                duration_ms = (time.time() - start) * 1000
                self._metrics.append({
                    "operation": operation,
                    "duration_ms": duration_ms,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })

    def record_token_usage(self, prompt_tokens: int, completion_tokens: int, model: str) -> None:
        self._metrics.append({
            "type": "token_usage",
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "model": model,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        logger.info(f"[{self.agent_id}] tokens: prompt={prompt_tokens} completion={completion_tokens} model={model}")

    def record_tool_call(self, tool_name: str, success: bool, duration_ms: float) -> None:
        self._metrics.append({
            "type": "tool_call",
            "tool_name": tool_name,
            "success": success,
            "duration_ms": duration_ms,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def record_decision(self, decision: str, confidence: float, reasoning: str = "") -> None:
        self._metrics.append({
            "type": "decision",
            "decision": decision,
            "confidence": confidence,
            "reasoning": reasoning,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def get_metrics(self) -> list[dict[str, Any]]:
        return self._metrics.copy()

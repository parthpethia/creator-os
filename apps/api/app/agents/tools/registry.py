"""Sprint 9: Enhanced ToolRegistry with telemetry, audit logs, and policy enforcement.

The registry wraps `app.agents.base.tools.ToolRegistry` with production grade
features needed by autonomous agents: structured execution contexts, audit logs,
metrics, and integration with the policy engine.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Awaitable, Callable
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from app.agents.base.tools import ToolRegistry, ToolResult, ToolSpec

logger = logging.getLogger(__name__)


class ToolExecutionContext(BaseModel):
    """Structured context attached to every tool execution."""

    workflow_run_id: UUID | None = None
    agent_run_id: UUID | None = None
    agent_id: str = "system"
    creator_id: UUID | None = None
    tenant_id: UUID | None = None
    correlation_id: str = Field(default_factory=lambda: uuid4().hex)
    permissions: list[str] = Field(default_factory=list)
    budget_remaining: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ToolAuditLog(BaseModel):
    """Audit record persisted after each tool call."""

    id: UUID = Field(default_factory=uuid4)
    tool_name: str
    agent_id: str
    workflow_run_id: UUID | None = None
    agent_run_id: UUID | None = None
    creator_id: UUID | None = None
    correlation_id: str
    success: bool
    error: str | None = None
    duration_ms: float
    started_at: datetime
    completed_at: datetime
    input_params: dict[str, Any] = {}
    output_summary: dict[str, Any] = {}
    cost_estimate: float | None = None
    tokens_used: int | None = None


class EnhancedToolRegistry:
    """Registry that adds telemetry, audit logging, and structured execution.

    Wraps the existing `ToolRegistry` and exposes the same `execute` interface
    but with a `context` argument that drives permission checks and audit logs.
    """

    def __init__(self, base: ToolRegistry | None = None) -> None:
        self._base = base or ToolRegistry()
        self._audit_logs: list[ToolAuditLog] = []
        self._metrics: dict[str, dict[str, float]] = {}
        self._max_audit_logs = 2000

    @property
    def base(self) -> ToolRegistry:
        return self._base

    def register(
        self, spec: ToolSpec, handler: Callable[..., Awaitable[Any]]
    ) -> None:
        self._base.register(spec, handler)

    def list_tools(self) -> list[ToolSpec]:
        return self._base.list_tools()

    def get_tools_for_role(self, role: str) -> list[ToolSpec]:
        return self._base.get_tools_for_role(role)

    def get_spec(self, tool_name: str) -> ToolSpec | None:
        for spec in self._base.list_tools():
            if spec.name == tool_name:
                return spec
        return None

    def _record_metric(self, tool_name: str, duration_ms: float, success: bool) -> None:
        m = self._metrics.setdefault(
            tool_name,
            {"calls": 0, "success": 0, "failures": 0, "total_ms": 0.0, "max_ms": 0.0},
        )
        m["calls"] += 1
        m["total_ms"] += duration_ms
        m["max_ms"] = max(m["max_ms"], duration_ms)
        m["success" if success else "failures"] += 1

    def get_metrics(self) -> dict[str, dict[str, float]]:
        snapshot: dict[str, dict[str, float]] = {}
        for tool, m in self._metrics.items():
            avg = m["total_ms"] / m["calls"] if m["calls"] else 0.0
            snapshot[tool] = {
                **m,
                "avg_ms": avg,
                "success_rate": (m["success"] / m["calls"]) if m["calls"] else 0.0,
            }
        return snapshot

    def get_audit_logs(self, limit: int = 200) -> list[ToolAuditLog]:
        return self._audit_logs[-limit:]

    async def execute(
        self,
        tool_name: str,
        params: dict[str, Any],
        context: ToolExecutionContext | None = None,
    ) -> ToolResult:
        ctx = context or ToolExecutionContext()
        spec = self.get_spec(tool_name)

        started_at = datetime.now(timezone.utc)
        start_perf = time.perf_counter()

        if spec is None:
            elapsed = (time.perf_counter() - start_perf) * 1000
            self._record_audit(
                tool_name=tool_name,
                ctx=ctx,
                started_at=started_at,
                duration_ms=elapsed,
                success=False,
                error=f"Unknown tool: {tool_name}",
                params=params,
                result_data=None,
            )
            return ToolResult(
                tool_name=tool_name,
                success=False,
                error=f"Unknown tool: {tool_name}",
                duration_ms=elapsed,
            )

        if spec.permissions and ctx.permissions:
            allowed = "all" in spec.permissions or any(
                p in spec.permissions for p in ctx.permissions
            )
            if not allowed:
                elapsed = (time.perf_counter() - start_perf) * 1000
                self._record_audit(
                    tool_name=tool_name,
                    ctx=ctx,
                    started_at=started_at,
                    duration_ms=elapsed,
                    success=False,
                    error="permission_denied",
                    params=params,
                    result_data=None,
                )
                return ToolResult(
                    tool_name=tool_name,
                    success=False,
                    error="permission_denied",
                    duration_ms=elapsed,
                )

        merged_context = {
            "agent_id": ctx.agent_id,
            "workflow_run_id": str(ctx.workflow_run_id) if ctx.workflow_run_id else None,
            "agent_run_id": str(ctx.agent_run_id) if ctx.agent_run_id else None,
            "creator_id": str(ctx.creator_id) if ctx.creator_id else None,
            "tenant_id": str(ctx.tenant_id) if ctx.tenant_id else None,
            "correlation_id": ctx.correlation_id,
            "metadata": ctx.metadata,
        }

        result = await self._base.execute(
            tool_name=tool_name, params=params, context=merged_context
        )
        elapsed = (time.perf_counter() - start_perf) * 1000
        self._record_metric(tool_name, elapsed, result.success)
        self._record_audit(
            tool_name=tool_name,
            ctx=ctx,
            started_at=started_at,
            duration_ms=elapsed,
            success=result.success,
            error=result.error,
            params=params,
            result_data=result.data,
        )
        return result

    def _record_audit(
        self,
        tool_name: str,
        ctx: ToolExecutionContext,
        started_at: datetime,
        duration_ms: float,
        success: bool,
        error: str | None,
        params: dict[str, Any],
        result_data: Any,
    ) -> None:
        output_summary: dict[str, Any] = {}
        if isinstance(result_data, dict):
            output_summary = {
                k: (v if not isinstance(v, (list, dict)) else f"<{type(v).__name__} len={len(v)}>")
                for k, v in list(result_data.items())[:10]
            }

        log_entry = ToolAuditLog(
            tool_name=tool_name,
            agent_id=ctx.agent_id,
            workflow_run_id=ctx.workflow_run_id,
            agent_run_id=ctx.agent_run_id,
            creator_id=ctx.creator_id,
            correlation_id=ctx.correlation_id,
            success=success,
            error=error,
            duration_ms=duration_ms,
            started_at=started_at,
            completed_at=datetime.now(timezone.utc),
            input_params={k: (v if isinstance(v, (str, int, float, bool)) else str(v)[:200]) for k, v in params.items()},
            output_summary=output_summary,
        )
        self._audit_logs.append(log_entry)
        if len(self._audit_logs) > self._max_audit_logs:
            self._audit_logs = self._audit_logs[-self._max_audit_logs:]
        logger.debug(
            "tool_exec name=%s success=%s duration_ms=%.2f agent=%s wf=%s",
            tool_name,
            success,
            duration_ms,
            ctx.agent_id,
            ctx.workflow_run_id,
        )


@lru_cache
def get_tool_registry() -> EnhancedToolRegistry:
    registry = EnhancedToolRegistry()
    register_default_tools(registry)
    return registry


def register_default_tools(registry: EnhancedToolRegistry) -> None:
    """Register the default production tool set."""
    from app.agents.tools.trend_tools import register_trend_tools
    from app.agents.tools.script_tools import register_script_tools
    from app.agents.tools.memory_tools import register_memory_tools
    from app.agents.tools.analytics_tools import register_analytics_tools

    register_trend_tools(registry)
    register_script_tools(registry)
    register_memory_tools(registry)
    register_analytics_tools(registry)

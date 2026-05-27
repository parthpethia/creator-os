import asyncio
import time
from typing import Any, Callable, Awaitable

from pydantic import BaseModel, Field


class ToolSpec(BaseModel):
    name: str
    description: str
    schema_def: dict[str, Any] = Field(default_factory=dict, alias="schema")
    permissions: list[str] = []
    timeout_seconds: int = 30
    max_retries: int = 1
    cost_estimate: float | None = None

    model_config = {"populate_by_name": True}


class ToolResult(BaseModel):
    tool_name: str
    success: bool
    data: Any = None
    error: str | None = None
    duration_ms: float = 0.0
    tokens_used: int | None = None


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}
        self._handlers: dict[str, Callable[..., Awaitable[Any]]] = {}

    def register(self, spec: ToolSpec, handler: Callable[..., Awaitable[Any]]) -> None:
        self._tools[spec.name] = spec
        self._handlers[spec.name] = handler

    def get_tools_for_role(self, role: str) -> list[ToolSpec]:
        return [
            spec
            for spec in self._tools.values()
            if role in spec.permissions or "all" in spec.permissions
        ]

    async def execute(
        self, tool_name: str, params: dict[str, Any], context: dict[str, Any] | None = None
    ) -> ToolResult:
        spec = self._tools.get(tool_name)
        if not spec:
            return ToolResult(tool_name=tool_name, success=False, error=f"Unknown tool: {tool_name}")

        handler = self._handlers[tool_name]
        last_error: str | None = None

        for attempt in range(spec.max_retries + 1):
            start = time.perf_counter()
            try:
                data = await asyncio.wait_for(
                    handler(params, context),
                    timeout=spec.timeout_seconds,
                )
                elapsed = (time.perf_counter() - start) * 1000
                return ToolResult(tool_name=tool_name, success=True, data=data, duration_ms=elapsed)

            except asyncio.TimeoutError:
                elapsed = (time.perf_counter() - start) * 1000
                last_error = f"Timeout after {spec.timeout_seconds}s (attempt {attempt + 1})"

            except Exception as exc:
                elapsed = (time.perf_counter() - start) * 1000
                last_error = f"{type(exc).__name__}: {exc} (attempt {attempt + 1})"

        return ToolResult(
            tool_name=tool_name, success=False, error=last_error, duration_ms=elapsed
        )

    def list_tools(self) -> list[ToolSpec]:
        return list(self._tools.values())

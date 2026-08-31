import asyncio
import json
import logging
from uuid import UUID
from contextvars import ContextVar
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from app.core.dependencies import get_current_user_id, _verify_access_token
from app.core.idempotency import enforce_idempotency
from typing import Any

logger = logging.getLogger(__name__)


_agent_user_id: ContextVar[UUID | None] = ContextVar("agent_user_id", default=None)


async def _require_agent_user(user_id: Annotated[UUID, Depends(get_current_user_id)]) -> UUID:
    _agent_user_id.set(user_id)
    return user_id


def _authenticated_user_id() -> UUID:
    user_id = _agent_user_id.get()
    if user_id is None:
        raise HTTPException(status_code=401, detail="Missing authenticated user")
    return user_id


def _bind_identity(payload: Any) -> UUID:
    """Reject mismatched identity fields and bind all identities to the JWT subject."""
    user_id = _authenticated_user_id()

    def visit(value: Any) -> None:
        if isinstance(value, dict):
            for field in ("creator_id", "tenant_id"):
                if field in value and value[field] is not None and UUID(str(value[field])) != user_id:
                    from app.repos.audit_logs_repo import AuditLogsRepository
                    try:
                        AuditLogsRepository().log_event_sync(
                            event_type="authz_denial",
                            user_id=user_id,
                            details={"reason": f"Tampered {field} in request payload", "provided": str(value[field])},
                        )
                    except Exception:
                        pass
                    raise HTTPException(status_code=403, detail=f"{field} does not match authenticated user")
                if field in value:
                    value[field] = user_id
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    if hasattr(payload, "model_dump"):
        visit(payload.__dict__)
        for field in ("creator_id", "tenant_id"):
            if hasattr(payload, field):
                setattr(payload, field, user_id)
    else:
        visit(payload)
    return user_id


def _require_workflow_owner(workflow_id: UUID, user_id: UUID) -> Any:
    """Authorize workflow access for both orchestration runtimes."""
    from app.agents.factory import get_orchestrator
    run = get_orchestrator()._runs.get(workflow_id)
    if run is not None:
        return _require_owned(run, user_id, "workflow")
    runtime = _ensure_autonomous_runtime()
    run = runtime.get_run(workflow_id)
    return _require_owned(run, user_id, "workflow")

def _require_owned(resource: Any, user_id: UUID, label: str = "resource") -> Any:
    """Ensure an in-memory resource belongs to the authenticated creator."""
    if resource is None:
        raise HTTPException(status_code=404, detail=f"{label.title()} not found")
    owner = getattr(resource, "creator_id", None) or getattr(resource, "user_id", None) or getattr(resource, "tenant_id", None)
    if owner is None or UUID(str(owner)) != user_id:
        from app.repos.audit_logs_repo import AuditLogsRepository
        try:
            AuditLogsRepository().log_event_sync(
                event_type="authz_denial",
                user_id=user_id,
                resource_type=label,
                details={"reason": "Cross-tenant access attempt"},
            )
        except Exception:
            pass
        raise HTTPException(status_code=403, detail=f"Forbidden: {label.title()} belongs to another creator/tenant")
    return resource


router = APIRouter(
    prefix="/agents",
    tags=["agents"],
    dependencies=[Depends(_require_agent_user)],
)


class ExecuteGoalRequest(BaseModel):
    goal: str
    context: dict[str, Any] = {}
    creator_id: UUID | None = None
    workflow_template: str | None = None
    platform: str | None = None
    idempotency_key: str | None = None


class ExecuteGoalResponse(BaseModel):
    workflow_id: UUID
    status: str
    message: str = "Workflow submitted successfully"


class WorkflowStatusResponse(BaseModel):
    id: UUID
    goal: str
    creator_id: UUID | None = None
    state: str
    started_at: str | None = None
    completed_at: str | None = None
    task_count: int = 0
    completed_tasks: int = 0
    failed_tasks: int = 0


class WorkflowDetailResponse(BaseModel):
    id: UUID
    goal: str
    creator_id: UUID | None = None
    state: str
    started_at: str | None = None
    completed_at: str | None = None
    task_count: int = 0
    completed_tasks: int = 0
    failed_tasks: int = 0
    tasks: dict[str, Any] = {}
    events: list[dict[str, Any]] = []


class RetryResponse(BaseModel):
    success: bool
    message: str


class TraceEvent(BaseModel):
    workflow_id: str
    event_type: str
    data: dict[str, Any] = {}
    timestamp: str


class TraceResponse(BaseModel):
    workflow_id: UUID
    events: list[TraceEvent] = []
    total_count: int = 0


class WorkflowListResponse(BaseModel):
    workflows: list[WorkflowStatusResponse]
    total: int


@router.post("/execute", response_model=ExecuteGoalResponse)
async def execute_goal(request: ExecuteGoalRequest, raw_request: Request):
    user_id = _bind_identity(request)
    enforce_idempotency(raw_request, idempotency_key=request.idempotency_key)
    """Submit a goal for autonomous agent execution.

    The orchestrator will plan tasks, assign agents, and execute the workflow.
    Returns a workflow_id for status tracking.
    """
    from app.agents.factory import get_orchestrator
    from app.agents.orchestration.workflows import WorkflowTemplate

    orchestrator = get_orchestrator()

    if request.workflow_template and request.creator_id:
        graph = None
        if request.workflow_template == "content_creation":
            graph = WorkflowTemplate.content_creation_workflow(
                creator_id=request.creator_id,
                goal=request.goal,
                platform=request.platform or "tiktok",
            )
        elif request.workflow_template == "trend_analysis":
            niche = request.context.get("niche", "general")
            graph = WorkflowTemplate.trend_analysis_workflow(
                creator_id=request.creator_id,
                niche=niche,
            )
        elif request.workflow_template == "review_and_improve":
            script_id = request.context.get("script_id")
            if script_id:
                graph = WorkflowTemplate.review_and_improve_workflow(
                    creator_id=request.creator_id,
                    script_id=UUID(script_id),
                )

        if graph:
            workflow_id = await orchestrator.submit_workflow(
                graph=graph,
                goal=request.goal,
                creator_id=request.creator_id,
            )
            return ExecuteGoalResponse(workflow_id=workflow_id, status="submitted")

    workflow_id = await orchestrator.submit_goal(
        goal=request.goal,
        context=request.context,
        creator_id=request.creator_id,
    )

    return ExecuteGoalResponse(workflow_id=workflow_id, status="submitted")


@router.post("/workflow", response_model=ExecuteGoalResponse)
async def submit_workflow(request: ExecuteGoalRequest, raw_request: Request):
    user_id = _bind_identity(request)
    enforce_idempotency(raw_request, idempotency_key=request.idempotency_key)
    """Submit a goal using the workflow planner (alias for /execute without template)."""
    from app.agents.factory import get_orchestrator

    orchestrator = get_orchestrator()
    workflow_id = await orchestrator.submit_goal(
        goal=request.goal,
        context=request.context,
        creator_id=request.creator_id,
    )

    return ExecuteGoalResponse(workflow_id=workflow_id, status="submitted")


@router.get("/status/{workflow_id}", response_model=WorkflowStatusResponse)
async def get_workflow_status(workflow_id: UUID):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    """Get the current status of a workflow run."""
    from app.agents.factory import get_orchestrator

    orchestrator = get_orchestrator()
    status = await orchestrator.get_status(workflow_id)

    if not status:
        raise HTTPException(status_code=404, detail="Workflow not found")

    return WorkflowStatusResponse(**status)


@router.get("/workflows/{workflow_id}", response_model=WorkflowDetailResponse)
async def get_workflow_detail(workflow_id: UUID):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    """Get detailed information about a workflow including tasks and events."""
    from app.agents.factory import get_orchestrator

    orchestrator = get_orchestrator()
    detail = await orchestrator.get_workflow_detail(workflow_id)

    if not detail:
        raise HTTPException(status_code=404, detail="Workflow not found")

    return WorkflowDetailResponse(**detail)


@router.get("/workflows", response_model=WorkflowListResponse)
async def list_workflows(limit: int = 50):
    """List recent workflow runs."""
    from app.agents.factory import get_orchestrator

    orchestrator = get_orchestrator()
    user_id = _authenticated_user_id()
    runs = [r for r in orchestrator.get_all_runs(limit=limit * 2) if r.get("creator_id") == str(user_id)][:limit]

    return WorkflowListResponse(
        workflows=[WorkflowStatusResponse(**r) for r in runs],
        total=len(runs),
    )


@router.post("/retry/{workflow_id}", response_model=RetryResponse)
async def retry_workflow(workflow_id: UUID):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    """Retry a failed or paused workflow."""
    from app.agents.factory import get_orchestrator

    orchestrator = get_orchestrator()
    success = await orchestrator.retry_workflow(workflow_id)

    if not success:
        raise HTTPException(
            status_code=400,
            detail="Workflow cannot be retried (not in failed/paused state)",
        )

    return RetryResponse(success=True, message="Workflow retry initiated")


@router.post("/cancel/{workflow_id}", response_model=RetryResponse)
async def cancel_workflow(workflow_id: UUID):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    """Cancel a running workflow."""
    from app.agents.factory import get_orchestrator

    orchestrator = get_orchestrator()
    success = await orchestrator.cancel_workflow(workflow_id)

    if not success:
        raise HTTPException(status_code=400, detail="Workflow cannot be cancelled")

    return RetryResponse(success=True, message="Workflow cancelled")


@router.get("/traces/{workflow_id}", response_model=TraceResponse)
async def get_workflow_traces(workflow_id: UUID):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    """Get execution trace events for a workflow."""
    from app.agents.factory import get_orchestrator

    orchestrator = get_orchestrator()
    detail = await orchestrator.get_workflow_detail(workflow_id)

    if not detail:
        raise HTTPException(status_code=404, detail="Workflow not found")

    events = [
        TraceEvent(
            workflow_id=str(workflow_id),
            event_type=e.get("event_type", "unknown"),
            data=e.get("data", {}),
            timestamp=e.get("timestamp", ""),
        )
        for e in detail.get("events", [])
    ]

    return TraceResponse(
        workflow_id=workflow_id,
        events=events,
        total_count=len(events),
    )


class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, list[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, workflow_id: str):
        await websocket.accept()
        if workflow_id not in self.active_connections:
            self.active_connections[workflow_id] = []
        self.active_connections[workflow_id].append(websocket)

    def disconnect(self, websocket: WebSocket, workflow_id: str):
        if workflow_id in self.active_connections:
            self.active_connections[workflow_id] = [
                ws for ws in self.active_connections[workflow_id] if ws != websocket
            ]
            if not self.active_connections[workflow_id]:
                del self.active_connections[workflow_id]

    async def broadcast(self, workflow_id: str, message: dict[str, Any]):
        import json

        if workflow_id in self.active_connections:
            dead = []
            for ws in self.active_connections[workflow_id]:
                try:
                    await ws.send_text(json.dumps(message, default=str))
                except Exception:
                    dead.append(ws)
            for ws in dead:
                self.active_connections[workflow_id].remove(ws)


ws_manager = ConnectionManager()


@router.websocket("/ws/{workflow_id}")
async def workflow_websocket(websocket: WebSocket, workflow_id: str):
    """WebSocket endpoint for real-time workflow event streaming with JWT handshake auth."""
    from app.core.dependencies import verify_websocket_token
    try:
        user_id = await verify_websocket_token(websocket)
    except HTTPException as exc:
        await websocket.close(code=4001, reason=str(exc.detail))
        return
    except Exception:
        await websocket.close(code=4001, reason="Authentication failed")
        return

    # Verify workflow ownership
    try:
        wf_uuid = UUID(workflow_id)
        _require_workflow_owner(wf_uuid, user_id)
    except HTTPException as exc:
        if exc.status_code == 403:
            await websocket.close(code=4003, reason="Forbidden cross-tenant access")
            return

    await ws_manager.connect(websocket, workflow_id)
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, workflow_id)


# =====================================================================
# Sprint 9 endpoints: autonomous runtime, approvals, policy, memory, tools
# =====================================================================


class AutonomousSubmitRequest(BaseModel):
    goal: str
    context: dict[str, Any] = {}
    creator_id: UUID | None = None
    tenant_id: UUID | None = None
    workflow_template: str | None = None
    platform: str | None = None
    max_revisions: int | None = None
    approve_min: float | None = None
    idempotency_key: str | None = None


class AutonomousSubmitResponse(BaseModel):
    workflow_id: UUID
    status: str
    message: str = "Autonomous workflow submitted"


class ApprovalDecisionRequest(BaseModel):
    feedback: dict[str, Any] | None = None


class ApprovalDecisionResponse(BaseModel):
    success: bool
    workflow_id: UUID
    decision: str
    message: str


_AUTONOMOUS_STREAM_LOOP: asyncio.AbstractEventLoop | None = None


def _autonomous_event_handler(event):
    """Bridge AutonomousRuntime events to the websocket connection manager."""
    payload = event.to_dict() if hasattr(event, "to_dict") else event
    workflow_id = payload.get("workflow_run_id") or payload.get("workflow_id")
    if not workflow_id:
        return

    if not _AUTONOMOUS_STREAM_LOOP:
        return
    try:
        asyncio.run_coroutine_threadsafe(
            ws_manager.broadcast(str(workflow_id), payload),
            _AUTONOMOUS_STREAM_LOOP,
        )
    except Exception as exc:
        logger.debug("autonomous event broadcast failed: %s", exc)


def _ensure_autonomous_runtime():
    """Lazy initialize the autonomous runtime and bind websocket stream."""
    global _AUTONOMOUS_STREAM_LOOP
    from app.agents.orchestration.autonomous_runtime import get_autonomous_runtime

    runtime = get_autonomous_runtime()
    if _AUTONOMOUS_STREAM_LOOP is None:
        try:
            _AUTONOMOUS_STREAM_LOOP = asyncio.get_event_loop()
            runtime.on_event(_autonomous_event_handler)
        except Exception:
            pass
    return runtime


@router.post("/autonomous/submit", response_model=AutonomousSubmitResponse)
async def submit_autonomous_workflow(request: AutonomousSubmitRequest, raw_request: Request):
    user_id = _bind_identity(request)
    enforce_idempotency(raw_request, idempotency_key=request.idempotency_key)
    """Submit a goal for the full autonomous workflow with revision loops."""
    from app.agents.orchestration.review_loop import ReviewThresholds
    from app.agents.policy import WorkflowBudget

    runtime = _ensure_autonomous_runtime()

    budget = WorkflowBudget()
    if request.max_revisions is not None:
        budget.max_revisions = max(0, int(request.max_revisions))

    thresholds = ReviewThresholds()
    if request.approve_min is not None:
        thresholds.approve_min = max(0.0, min(1.0, float(request.approve_min)))
        thresholds.max_revisions = budget.max_revisions

    context = {**request.context}
    if request.platform:
        context.setdefault("platform", request.platform)

    workflow_id = await runtime.submit(
        goal=request.goal,
        creator_id=request.creator_id,
        tenant_id=request.tenant_id,
        context=context,
        budget=budget,
        thresholds=thresholds,
        workflow_template=request.workflow_template,
    )
    return AutonomousSubmitResponse(workflow_id=workflow_id, status="submitted")


@router.get("/autonomous/status/{workflow_id}")
async def get_autonomous_status(workflow_id: UUID):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    runtime = _ensure_autonomous_runtime()
    run = runtime.get_run(workflow_id)
    if not run:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return run.snapshot()


@router.get("/autonomous/workflows")
async def list_autonomous_workflows(limit: int = 50):
    runtime = _ensure_autonomous_runtime()
    user_id = _authenticated_user_id()
    return {"workflows": [r for r in runtime.list_runs(limit=limit * 2) if r.get("creator_id") == str(user_id)][:limit]}


@router.get("/autonomous/{workflow_id}/events")
async def get_autonomous_events(workflow_id: UUID, limit: int = 200):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    runtime = _ensure_autonomous_runtime()
    run = runtime.get_run(workflow_id)
    if not run:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return {"events": [e.to_dict() for e in run.events[-limit:]]}


@router.get("/autonomous/{workflow_id}/messages")
async def get_autonomous_messages(workflow_id: UUID, limit: int = 200):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    runtime = _ensure_autonomous_runtime()
    run = runtime.get_run(workflow_id)
    if not run:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return {
        "messages": [
            {
                "id": str(m.id),
                "from_agent": m.from_agent,
                "to_agent": m.to_agent,
                "type": m.message_type.value,
                "payload": m.payload,
                "created_at": m.created_at.isoformat(),
            }
            for m in run.bus.history(limit=limit)
        ]
    }


@router.post("/approve/{workflow_id}", response_model=ApprovalDecisionResponse)
async def approve_workflow(workflow_id: UUID, request: ApprovalDecisionRequest | None = None):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    runtime = _ensure_autonomous_runtime()
    payload = request.feedback if request else None
    success = await runtime.approve(workflow_id, decision=True, feedback=payload)
    if not success:
        raise HTTPException(status_code=400, detail="Workflow is not awaiting approval")
    return ApprovalDecisionResponse(
        success=True,
        workflow_id=workflow_id,
        decision="approved",
        message="Workflow resumed",
    )


@router.post("/reject/{workflow_id}", response_model=ApprovalDecisionResponse)
async def reject_workflow(workflow_id: UUID, request: ApprovalDecisionRequest | None = None):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    runtime = _ensure_autonomous_runtime()
    payload = request.feedback if request else None
    success = await runtime.approve(workflow_id, decision=False, feedback=payload)
    if not success:
        raise HTTPException(status_code=400, detail="Workflow is not awaiting approval")
    return ApprovalDecisionResponse(
        success=True,
        workflow_id=workflow_id,
        decision="rejected",
        message="Workflow rejected",
    )


@router.post("/autonomous/cancel/{workflow_id}")
async def cancel_autonomous(workflow_id: UUID):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    runtime = _ensure_autonomous_runtime()
    success = await runtime.cancel(workflow_id)
    if not success:
        raise HTTPException(status_code=400, detail="Workflow cannot be cancelled")
    return {"success": True}


@router.get("/tools")
async def list_tools():
    from app.agents.tools import get_tool_registry

    registry = get_tool_registry()
    return {
        "tools": [
            {
                "name": spec.name,
                "description": spec.description,
                "permissions": spec.permissions,
                "timeout_seconds": spec.timeout_seconds,
                "max_retries": spec.max_retries,
            }
            for spec in registry.list_tools()
        ],
        "metrics": registry.get_metrics(),
    }


@router.get("/tools/audit-logs")
async def get_tool_audit_logs(limit: int = 200):
    from app.agents.tools import get_tool_registry

    registry = get_tool_registry()
    logs = registry.get_audit_logs(limit=limit)
    return {"logs": [log.model_dump(mode="json") for log in logs]}


@router.get("/models")
async def list_models():
    from app.agents.models import get_model_router

    router_ = get_model_router()
    return {
        "models": router_.list_models(),
        "stats": router_.get_stats(),
    }


@router.get("/policy/decisions")
async def list_policy_decisions(limit: int = 100):
    from app.agents.policy import get_policy_engine

    engine = get_policy_engine()
    return {
        "decisions": [d.model_dump(mode="json") for d in engine.get_history(limit=limit)],
    }


@router.get("/memory/retrieve")
async def memory_retrieve(query: str, creator_id: UUID | None = None, limit: int = 8):
    user_id = _authenticated_user_id()
    if creator_id is not None and creator_id != user_id:
        raise HTTPException(status_code=403, detail="creator_id does not match authenticated user")
    creator_id = user_id
    from app.agents.shared.memory.influence import get_memory_influence_service

    service = get_memory_influence_service()
    influence = await service.gather(creator_id=creator_id, goal=query, limit=limit)
    return influence.to_dict()


@router.get("/templates")
async def list_workflow_templates():
    from app.agents.orchestration.workflow_templates import list_templates

    return {"templates": list_templates()}


@router.get("/metrics")
async def get_execution_metrics_endpoint():
    from app.agents.orchestration.metrics import get_execution_metrics
    from app.agents.tools import get_tool_registry
    from app.agents.models import get_model_router

    return {
        "runtime": get_execution_metrics().snapshot(),
        "tools": get_tool_registry().get_metrics(),
        "models": get_model_router().get_stats(),
    }


# =====================================================================
# Sprint 10: replay, fork, learning, cost, analytics, reliability
# =====================================================================


class ForkWorkflowRequest(BaseModel):
    fork_from_event_index: int | None = None
    overrides: dict[str, Any] = {}
    re_execute: bool = True


class CompareWorkflowRequest(BaseModel):
    other_workflow_id: UUID


class TournamentRequest(BaseModel):
    candidates: list[dict[str, Any]]


class FeedbackIngestRequest(BaseModel):
    workflow_run_id: UUID | None = None
    creator_id: UUID | None = None
    rating: float
    feedback_type: str = "manual"
    metrics: dict[str, Any] = {}
    comment: str | None = None
    idempotency_key: str | None = None


def _replay_fork_service():
    from app.agents.orchestration.replay_fork import ReplayForkService

    return ReplayForkService(_ensure_autonomous_runtime())


@router.post("/replay/{workflow_id}")
async def replay_workflow(workflow_id: UUID):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    try:
        payload = _replay_fork_service().replay(workflow_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if not payload:
        raise HTTPException(status_code=404, detail="No snapshot available for replay")
    return payload


@router.post("/fork/{workflow_id}")
async def fork_workflow(workflow_id: UUID, request: ForkWorkflowRequest):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    try:
        child_id = await _replay_fork_service().fork(
            workflow_id,
            fork_from_event_index=request.fork_from_event_index,
            overrides=request.overrides,
            re_execute=request.re_execute,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"workflow_id": child_id, "parent_workflow_id": str(workflow_id), "status": "forked"}


@router.get("/compare/{workflow_id}")
async def compare_workflows(workflow_id: UUID, other_workflow_id: UUID):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    try:
        return _replay_fork_service().compare(workflow_id, other_workflow_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/workflow/versions/{workflow_id}")
async def workflow_versions(workflow_id: UUID):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    return {"versions": _replay_fork_service().versions(workflow_id)}


@router.get("/workflow/lineage/{workflow_id}")
async def workflow_lineage(workflow_id: UUID):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    return {"branches": _replay_fork_service().lineage(workflow_id)}


@router.get("/costs/{workflow_id}")
async def workflow_costs(workflow_id: UUID):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    from app.agents.governance.cost_governance import get_cost_governance

    costs = get_cost_governance().get_workflow_costs(workflow_id)
    if not costs:
        runtime = _ensure_autonomous_runtime()
        run = runtime.get_run(workflow_id)
        if run:
            get_cost_governance().record_from_run(run)
            costs = get_cost_governance().get_workflow_costs(workflow_id)
    if not costs:
        raise HTTPException(status_code=404, detail="Cost data not found")
    return costs


@router.get("/analytics")
async def agents_analytics():
    from app.agents.analytics.effectiveness import get_agent_analytics
    from app.agents.policy.adaptive_rules import get_adaptive_policy

    return {
        **get_agent_analytics().snapshot(),
        "optimization_strategies": get_adaptive_policy().optimization_strategies(),
    }


@router.get("/memory/health")
async def memory_health():
    from app.agents.shared.memory.health import get_memory_health_service

    service = get_memory_health_service()
    return await service.assess()


@router.get("/memory/health/prune-preview")
async def memory_prune_preview(min_trust: float = 0.25):
    from app.agents.shared.memory.health import get_memory_health_service

    return await get_memory_health_service().prune_policy_preview(min_trust=min_trust)


@router.post("/feedback")
async def ingest_feedback(request: FeedbackIngestRequest, raw_request: Request):
    user_id = _bind_identity(request)
    enforce_idempotency(raw_request, idempotency_key=request.idempotency_key)
    from app.agents.learning.outcomes import get_outcome_learning

    entry = get_outcome_learning().record_feedback(
        workflow_run_id=request.workflow_run_id,
        creator_id=request.creator_id,
        rating=request.rating,
        feedback_type=request.feedback_type,
        metrics=request.metrics,
        comment=request.comment,
    )
    return {"recorded": True, "entry": entry}


@router.post("/tournament")
async def run_tournament(request: TournamentRequest):
    from app.agents.evaluation.tournament import tournament_select

    if len(request.candidates) < 2:
        raise HTTPException(status_code=400, detail="At least two candidates required")
    return await tournament_select(request.candidates)


@router.get("/reliability")
async def reliability_diagnostics():
    from app.agents.reliability.diagnostics import get_reliability_diagnostics

    runtime = _ensure_autonomous_runtime()
    return get_reliability_diagnostics().scan(runtime)


@router.post("/reliability/recover/{workflow_id}")
async def recover_workflow(workflow_id: UUID, cancel: bool = True):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    from app.agents.reliability.diagnostics import get_reliability_diagnostics

    runtime = _ensure_autonomous_runtime()
    ok = await get_reliability_diagnostics().recover_stuck(runtime, workflow_id, cancel=cancel)
    if not ok:
        raise HTTPException(status_code=400, detail="Recovery failed")
    return {"success": True}


@router.get("/costs/forecast")
async def cost_forecast(expected_tool_calls: int = 20, expected_tokens: int = 50000):
    from app.agents.governance.cost_governance import get_cost_governance

    return get_cost_governance().forecast(
        expected_tool_calls=expected_tool_calls,
        expected_tokens=expected_tokens,
    )


# =====================================================================
# Sprint 11: self-optimizing intelligence infrastructure
# =====================================================================


class OptimizeStrategiesRequest(BaseModel):
    auto_evolve: bool = True


class StartExperimentRequest(BaseModel):
    name: str
    baseline_strategy_id: UUID
    challenger_strategy_id: UUID | None = None
    rollout_percent: float = 0.1
    min_sample_size: int = 10
    confidence_threshold: float = 0.95


class KnowledgeGraphQuery(BaseModel):
    start_type: str = "strategy"
    start_id: str
    max_depth: int = 3


@router.post("/strategies/optimize")
async def optimize_strategies(request: OptimizeStrategiesRequest):
    from app.agents.optimization.strategy_engine import get_strategy_engine

    return get_strategy_engine().optimize(auto_evolve=request.auto_evolve)


@router.get("/strategies")
async def list_execution_strategies(include_archived: bool = False):
    from app.agents.optimization.strategy_engine import get_strategy_engine

    engine = get_strategy_engine()
    return {
        "strategies": engine.list_strategies(include_archived=include_archived),
        "rankings": engine.rankings_snapshot(),
    }


@router.post("/experiments/start")
async def start_strategy_experiment(request: StartExperimentRequest):
    from app.agents.governance.performance_governance import get_performance_governance
    from app.agents.optimization.experiments import get_experiment_manager
    from app.agents.optimization.strategy_engine import get_strategy_engine

    baseline = get_strategy_engine().get(request.baseline_strategy_id)
    if not baseline:
        raise HTTPException(status_code=404, detail="Baseline strategy not found")
    risk = get_performance_governance().score_experiment_risk(
        request.rollout_percent,
        baseline.effectiveness_score,
    )
    if risk > 0.85:
        raise HTTPException(status_code=400, detail="Experiment risk score too high")
    try:
        exp = get_experiment_manager().start(
            name=request.name,
            baseline_strategy_id=request.baseline_strategy_id,
            challenger_strategy_id=request.challenger_strategy_id,
            rollout_percent=request.rollout_percent,
            min_sample_size=request.min_sample_size,
            confidence_threshold=request.confidence_threshold,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"experiment": exp.to_dict(), "risk_score": round(risk, 4)}


@router.get("/experiments")
async def list_strategy_experiments(limit: int = 50):
    from app.agents.optimization.experiments import get_experiment_manager

    return {"experiments": get_experiment_manager().list_experiments(limit=limit)}


@router.get("/reinforcement")
async def get_reinforcement_history(limit: int = 100):
    from app.agents.optimization.reinforcement import get_reinforcement_engine

    engine = get_reinforcement_engine()
    return {
        "trends": engine.recent_trends(),
        "events": engine.list_events(limit=limit),
    }


@router.get("/routing/effectiveness")
async def routing_effectiveness(task_type: str | None = None):
    from app.agents.models import get_model_router
    from app.agents.models.routing_intelligence import get_routing_intelligence

    if task_type:
        return {"effectiveness": get_routing_intelligence().effectiveness_report(task_type)}
    return get_model_router().routing_analytics()


@router.get("/knowledge/graph")
async def knowledge_graph(
    start_type: str | None = None,
    start_id: str | None = None,
    max_depth: int = 3,
    limit: int = 200,
):
    from app.agents.knowledge.graph import get_knowledge_graph

    graph = get_knowledge_graph()
    if start_type and start_id:
        return graph.traverse(start_type, start_id, max_depth=max_depth)
    return graph.subgraph(limit=limit)


@router.get("/intelligence/analytics")
async def intelligence_analytics():
    from app.agents.analytics.intelligence import get_intelligence_analytics

    return get_intelligence_analytics().full_dashboard()


class OutcomeIngestItem(BaseModel):
    platform: str
    metrics: dict[str, Any] = {}
    workflow_run_id: UUID | None = None
    content_outcome_id: UUID | None = None
    creator_id: UUID | None = None
    retention_curve: list[float] = []
    approval: dict[str, Any] | None = None
    creator_feedback: dict[str, Any] | None = None
    reconcile_key: str | None = None
    delay_hours: float | None = None


class OutcomeIngestRequest(BaseModel):
    items: list[OutcomeIngestItem] = []
    platform: str | None = None
    metrics: dict[str, Any] | None = None
    workflow_run_id: UUID | None = None
    content_outcome_id: UUID | None = None
    creator_id: UUID | None = None


@router.post("/outcomes/ingest")
async def ingest_outcomes(request: OutcomeIngestRequest):
    user_id = _bind_identity(request)
    from app.agents.feedback.ingestion import get_feedback_ingestion
    from app.agents.feedback.schemas import IngestPayload, Platform

    pipeline = get_feedback_ingestion()
    payloads: list[IngestPayload] = []
    if request.items:
        for item in request.items:
            try:
                plat = Platform(item.platform)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=f"Unknown platform: {item.platform}") from exc
            payloads.append(
                IngestPayload(
                    platform=plat,
                    metrics=item.metrics,
                    workflow_run_id=item.workflow_run_id,
                    content_outcome_id=item.content_outcome_id,
                    creator_id=item.creator_id,
                    retention_curve=item.retention_curve,
                    approval=item.approval,
                    creator_feedback=item.creator_feedback,
                    reconcile_key=item.reconcile_key,
                )
            )
    elif request.platform and request.metrics is not None:
        try:
            plat = Platform(request.platform)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Unknown platform: {request.platform}") from exc
        payloads.append(
            IngestPayload(
                platform=plat,
                metrics=request.metrics,
                workflow_run_id=request.workflow_run_id,
                content_outcome_id=request.content_outcome_id,
                creator_id=request.creator_id,
            )
        )
    else:
        raise HTTPException(status_code=400, detail="Provide items[] or platform+metrics")

    if len(payloads) == 1:
        try:
            return pipeline.ingest(payloads[0])
        except Exception as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
    return pipeline.ingest_batch(payloads)


@router.get("/outcomes/{outcome_id}")
async def get_content_outcome(outcome_id: UUID):
    from app.agents.feedback.publishing import get_publishing_pipeline

    outcome = get_publishing_pipeline().get(outcome_id)
    _require_owned(outcome, _authenticated_user_id(), "outcome")


@router.get("/creator/profile/{creator_id}")
async def get_creator_intelligence_profile(creator_id: UUID):
    user_id = _authenticated_user_id()
    if creator_id != user_id:
        raise HTTPException(status_code=404, detail="Creator profile not found")
    creator_id = user_id
    from app.agents.creator_intelligence.profiles import get_creator_intelligence

    profile = get_creator_intelligence().get_or_create(creator_id)
    return profile.to_dict()


@router.get("/audience/insights/{creator_id}")
async def get_audience_insights(creator_id: UUID):
    user_id = _authenticated_user_id()
    if creator_id != user_id:
        raise HTTPException(status_code=404, detail="Audience profile not found")
    creator_id = user_id
    from app.agents.audience.intelligence import get_audience_intelligence

    return get_audience_intelligence().insights(creator_id)


@router.get("/evaluator/accuracy")
async def get_evaluator_accuracy():
    from app.agents.shared.evaluation.calibration import get_real_world_evaluator

    return get_real_world_evaluator().accuracy_report()


@router.get("/reinforcement/history")
async def get_reinforcement_history_v2(limit: int = 100):
    from app.agents.optimization.outcome_reinforcement import get_outcome_reinforcement
    from app.agents.optimization.reinforcement import get_reinforcement_engine

    engine = get_reinforcement_engine()
    return {
        "trends": engine.recent_trends(),
        "events": engine.list_events(limit=limit),
        "external_updates": get_outcome_reinforcement().list_updates(limit=limit),
    }


@router.get("/strategy/generations")
async def list_strategy_generations(limit: int = 50):
    from app.agents.optimization.strategy_evolution import get_strategy_evolution

    return {"generations": get_strategy_evolution().list_generations(limit=limit)}


@router.get("/business/intelligence")
async def business_intelligence_dashboard():
    from app.agents.analytics.business_intelligence import get_business_intelligence

    return get_business_intelligence().dashboard()


@router.post("/recover/{workflow_id}")
async def recover_workflow_autonomous(workflow_id: UUID, cancel: bool = False, reroute: bool = True):
    _require_workflow_owner(workflow_id, _authenticated_user_id())
    from app.agents.reliability.self_healing import get_self_healing_reliability

    runtime = _ensure_autonomous_runtime()
    result = await get_self_healing_reliability().recover_autonomous(
        runtime, workflow_id, cancel=cancel, reroute=reroute
    )
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("reason", "Recovery failed"))
    return result

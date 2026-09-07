import { apiRequest } from "./client";

export interface ExecuteGoalRequest {
  goal: string;
  context?: Record<string, unknown>;
  creator_id?: string;
  workflow_template?: string;
  platform?: string;
}

export interface ExecuteGoalResponse {
  workflow_id: string;
  status: string;
  message: string;
}

export interface WorkflowStatus {
  id: string;
  goal: string;
  creator_id: string | null;
  state: string;
  started_at: string | null;
  completed_at: string | null;
  task_count: number;
  completed_tasks: number;
  failed_tasks: number;
}

export interface WorkflowTask {
  name: string;
  agent_type: string;
  state: string;
  retries: number;
  result: Record<string, unknown> | null;
}

export interface WorkflowDetail extends WorkflowStatus {
  tasks: Record<string, WorkflowTask>;
  events: TraceEvent[];
}

export interface TraceEvent {
  workflow_id: string;
  event_type: string;
  data: Record<string, unknown>;
  timestamp: string;
}

export interface TraceResponse {
  workflow_id: string;
  events: TraceEvent[];
  total_count: number;
}

export async function executeGoal(
  request: ExecuteGoalRequest,
): Promise<ExecuteGoalResponse> {
  return apiRequest<ExecuteGoalResponse>({
    method: "POST",
    path: "/api/v1/agents/execute",
    body: request,
  });
}

export async function listWorkflows(
  limit = 50,
): Promise<{ workflows: WorkflowStatus[]; total: number }> {
  return apiRequest<{ workflows: WorkflowStatus[]; total: number }>({
    method: "GET",
    path: `/api/v1/agents/workflows?limit=${limit}`,
  });
}

export async function getWorkflowStatus(
  id: string,
): Promise<WorkflowStatus> {
  return apiRequest<WorkflowStatus>({
    method: "GET",
    path: `/api/v1/agents/status/${id}`,
  });
}

export async function getWorkflowDetail(
  id: string,
): Promise<WorkflowDetail> {
  return apiRequest<WorkflowDetail>({
    method: "GET",
    path: `/api/v1/agents/workflows/${id}`,
  });
}

export async function retryWorkflow(
  id: string,
): Promise<{ success: boolean; message: string }> {
  return apiRequest<{ success: boolean; message: string }>({
    method: "POST",
    path: `/api/v1/agents/retry/${id}`,
  });
}

export async function cancelWorkflow(
  id: string,
): Promise<{ success: boolean; message: string }> {
  return apiRequest<{ success: boolean; message: string }>({
    method: "POST",
    path: `/api/v1/agents/cancel/${id}`,
  });
}

export async function getWorkflowTraces(
  id: string,
): Promise<TraceResponse> {
  return apiRequest<TraceResponse>({
    method: "GET",
    path: `/api/v1/agents/traces/${id}`,
  });
}

// -----------------------------------------------------------
// Sprint 9: Autonomous runtime types and API
// -----------------------------------------------------------

export interface AutonomousSubmitRequest {
  goal: string;
  context?: Record<string, unknown>;
  creator_id?: string;
  tenant_id?: string;
  workflow_template?: string;
  platform?: string;
  max_revisions?: number;
  approve_min?: number;
}

export interface AutonomousSubmitResponse {
  workflow_id: string;
  status: string;
  message: string;
}

export interface AutonomousBudget {
  max_tokens: number;
  tokens_used: number;
  max_tool_calls: number;
  tool_calls_used: number;
  max_revisions: number;
  revisions_used: number;
  max_cost_usd: number;
  cost_used: number;
}

export interface ReviewVerdictDTO {
  decision: "APPROVED" | "REVISE" | "REJECT" | "ESCALATE";
  overall_score: number;
  suggestions: string[];
  issues: string[];
  confidence: number;
  reasoning: string;
  metadata: Record<string, unknown>;
}

export interface AutonomousRunSnapshot {
  id: string;
  goal: string;
  creator_id: string | null;
  tenant_id: string | null;
  state: string;
  started_at: string | null;
  completed_at: string | null;
  revision_count: number;
  budget: AutonomousBudget;
  last_verdict: ReviewVerdictDTO | null;
  paused_for_approval: boolean;
  approval_payload: Record<string, unknown> | null;
  final_output: Record<string, unknown> | null;
}

export interface AutonomousEvent {
  workflow_run_id: string;
  event_type: string;
  agent_id: string | null;
  data: Record<string, unknown>;
  timestamp: string;
}

export interface AutonomousMessage {
  id: string;
  from_agent: string;
  to_agent: string;
  type: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface WorkflowTemplateDTO {
  template_id: string;
  name: string;
  description: string;
  agents: string[];
  tool_permissions: string[];
  memory_categories: string[];
  approval_required: boolean;
  budget: Record<string, number>;
  thresholds: Record<string, number>;
  default_context: Record<string, unknown>;
}

export interface ToolDescriptor {
  name: string;
  description: string;
  permissions: string[];
  timeout_seconds: number;
  max_retries: number;
}

export interface ToolAuditLogDTO {
  id: string;
  tool_name: string;
  agent_id: string;
  workflow_run_id: string | null;
  success: boolean;
  error: string | null;
  duration_ms: number;
  started_at: string;
  completed_at: string;
  input_params: Record<string, unknown>;
  output_summary: Record<string, unknown>;
}

export interface PolicyDecisionDTO {
  id: string;
  outcome: "allow" | "deny" | "require_approval" | "escalate";
  reason: string;
  workflow_run_id: string | null;
  agent_id: string | null;
  action: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface MemoryInfluenceDTO {
  creator_id: string | null;
  query: string;
  entry_count: number;
  entries: Array<Record<string, unknown>>;
  summary: string;
  style_hints: string[];
  success_patterns: string[];
  failure_patterns: string[];
  audience_hints: string[];
  influence_score: number;
  trace_id: string;
  retrieved_at: string;
}

export interface ExecutionMetricsSnapshot {
  runtime: {
    workflows_total?: number;
    succeeded?: number;
    failed?: number;
    success_rate?: number;
    avg_duration_ms?: number;
    avg_revisions?: number;
    tokens_total?: number;
    cost_total_usd?: number;
    queue_lag_avg_ms?: number;
    websocket_avg_fanout?: number;
    uptime_s?: number;
    captured_at?: string;
  };
  tools: Record<string, Record<string, number>>;
  models: Record<string, Record<string, number>>;
}

export async function submitAutonomous(
  request: AutonomousSubmitRequest,
): Promise<AutonomousSubmitResponse> {
  return apiRequest<AutonomousSubmitResponse>({
    method: "POST",
    path: "/api/v1/agents/autonomous/submit",
    body: request,
  });
}

export async function getAutonomousStatus(
  id: string,
): Promise<AutonomousRunSnapshot> {
  return apiRequest<AutonomousRunSnapshot>({
    method: "GET",
    path: `/api/v1/agents/autonomous/status/${id}`,
  });
}

export async function listAutonomousWorkflows(
  limit = 50,
): Promise<{ workflows: AutonomousRunSnapshot[] }> {
  return apiRequest<{ workflows: AutonomousRunSnapshot[] }>({
    method: "GET",
    path: `/api/v1/agents/autonomous/workflows?limit=${limit}`,
  });
}

export async function getAutonomousEvents(
  id: string,
  limit = 200,
): Promise<{ events: AutonomousEvent[] }> {
  return apiRequest<{ events: AutonomousEvent[] }>({
    method: "GET",
    path: `/api/v1/agents/autonomous/${id}/events?limit=${limit}`,
  });
}

export async function getAutonomousMessages(
  id: string,
  limit = 200,
): Promise<{ messages: AutonomousMessage[] }> {
  return apiRequest<{ messages: AutonomousMessage[] }>({
    method: "GET",
    path: `/api/v1/agents/autonomous/${id}/messages?limit=${limit}`,
  });
}

export async function approveAutonomousWorkflow(
  id: string,
  feedback?: Record<string, unknown>,
): Promise<{ success: boolean; decision: string }> {
  return apiRequest<{ success: boolean; decision: string }>({
    method: "POST",
    path: `/api/v1/agents/approve/${id}`,
    body: feedback ? { feedback } : undefined,
  });
}

export async function rejectAutonomousWorkflow(
  id: string,
  feedback?: Record<string, unknown>,
): Promise<{ success: boolean; decision: string }> {
  return apiRequest<{ success: boolean; decision: string }>({
    method: "POST",
    path: `/api/v1/agents/reject/${id}`,
    body: feedback ? { feedback } : undefined,
  });
}

export async function cancelAutonomousWorkflow(
  id: string,
): Promise<{ success: boolean }> {
  return apiRequest<{ success: boolean }>({
    method: "POST",
    path: `/api/v1/agents/autonomous/cancel/${id}`,
  });
}

export async function listWorkflowTemplates(): Promise<{ templates: WorkflowTemplateDTO[] }> {
  return apiRequest<{ templates: WorkflowTemplateDTO[] }>({
    method: "GET",
    path: "/api/v1/agents/templates",
  });
}

export async function listAgentTools(): Promise<{
  tools: ToolDescriptor[];
  metrics: Record<string, Record<string, number>>;
}> {
  return apiRequest<{
    tools: ToolDescriptor[];
    metrics: Record<string, Record<string, number>>;
  }>({ method: "GET", path: "/api/v1/agents/tools" });
}

export async function listAgentToolAuditLogs(
  limit = 200,
): Promise<{ logs: ToolAuditLogDTO[] }> {
  return apiRequest<{ logs: ToolAuditLogDTO[] }>({
    method: "GET",
    path: `/api/v1/agents/tools/audit-logs?limit=${limit}`,
  });
}

export async function listPolicyDecisions(
  limit = 100,
): Promise<{ decisions: PolicyDecisionDTO[] }> {
  return apiRequest<{ decisions: PolicyDecisionDTO[] }>({
    method: "GET",
    path: `/api/v1/agents/policy/decisions?limit=${limit}`,
  });
}

export async function retrieveMemoryInfluence(
  query: string,
  creatorId?: string,
  limit = 8,
): Promise<MemoryInfluenceDTO> {
  const qs = new URLSearchParams({ query, limit: String(limit) });
  if (creatorId) qs.set("creator_id", creatorId);
  return apiRequest<MemoryInfluenceDTO>({
    method: "GET",
    path: `/api/v1/agents/memory/retrieve?${qs.toString()}`,
  });
}

export async function getExecutionMetrics(): Promise<ExecutionMetricsSnapshot> {
  return apiRequest<ExecutionMetricsSnapshot>({
    method: "GET",
    path: "/api/v1/agents/metrics",
  });
}

export async function listAvailableModels(): Promise<{
  models: Array<{
    provider: string;
    model: string;
    capabilities: string[];
    cost_per_1k_tokens: number;
    latency_p50_ms: number;
    max_tokens: number;
  }>;
  stats: Record<string, Record<string, number>>;
}> {
  return apiRequest({ method: "GET", path: "/api/v1/agents/models" });
}

export async function replayWorkflow(id: string): Promise<Record<string, unknown>> {
  return apiRequest({ method: "POST", path: `/api/v1/agents/replay/${id}` });
}

export async function forkWorkflow(
  id: string,
  body: {
    fork_from_event_index?: number;
    overrides?: Record<string, unknown>;
    re_execute?: boolean;
  },
): Promise<{ workflow_id: string; parent_workflow_id: string; status: string }> {
  return apiRequest({
    method: "POST",
    path: `/api/v1/agents/fork/${id}`,
    body,
  });
}

export async function compareWorkflows(
  id: string,
  otherWorkflowId: string,
): Promise<Record<string, unknown>> {
  return apiRequest({
    method: "GET",
    path: `/api/v1/agents/compare/${id}?other_workflow_id=${otherWorkflowId}`,
  });
}

export async function getWorkflowVersions(id: string): Promise<{ versions: unknown[] }> {
  return apiRequest({ method: "GET", path: `/api/v1/agents/workflow/versions/${id}` });
}

export async function getWorkflowLineage(id: string): Promise<{ branches: unknown[] }> {
  return apiRequest({ method: "GET", path: `/api/v1/agents/workflow/lineage/${id}` });
}

export async function getWorkflowCosts(id: string): Promise<Record<string, unknown>> {
  return apiRequest({ method: "GET", path: `/api/v1/agents/costs/${id}` });
}

export async function getAgentsAnalytics(): Promise<Record<string, unknown>> {
  return apiRequest({ method: "GET", path: "/api/v1/agents/analytics" });
}

export async function getMemoryHealth(): Promise<Record<string, unknown>> {
  return apiRequest({ method: "GET", path: "/api/v1/agents/memory/health" });
}

export async function submitAgentFeedback(body: {
  workflow_run_id?: string;
  creator_id?: string;
  rating: number;
  feedback_type?: string;
  metrics?: Record<string, unknown>;
  comment?: string;
}): Promise<{ recorded: boolean; entry: Record<string, unknown> }> {
  return apiRequest({ method: "POST", path: "/api/v1/agents/feedback", body });
}

export async function getReliabilityDiagnostics(): Promise<Record<string, unknown>> {
  return apiRequest({ method: "GET", path: "/api/v1/agents/reliability" });
}

export async function getIntelligenceAnalytics(): Promise<Record<string, unknown>> {
  return apiRequest({ method: "GET", path: "/api/v1/agents/intelligence/analytics" });
}

export async function listExecutionStrategies(): Promise<{
  strategies: Array<Record<string, unknown>>;
  rankings: Array<Record<string, unknown>>;
}> {
  return apiRequest({ method: "GET", path: "/api/v1/agents/strategies" });
}

export async function optimizeExecutionStrategies(body?: {
  auto_evolve?: boolean;
}): Promise<Record<string, unknown>> {
  return apiRequest({ method: "POST", path: "/api/v1/agents/strategies/optimize", body: body ?? {} });
}

export async function listStrategyExperiments(
  limit = 50,
): Promise<{ experiments: Array<Record<string, unknown>> }> {
  return apiRequest({ method: "GET", path: `/api/v1/agents/experiments?limit=${limit}` });
}

export async function startStrategyExperiment(body: {
  name: string;
  baseline_strategy_id: string;
  challenger_strategy_id?: string;
  rollout_percent?: number;
  min_sample_size?: number;
}): Promise<Record<string, unknown>> {
  return apiRequest({ method: "POST", path: "/api/v1/agents/experiments/start", body });
}

export async function getReinforcementHistory(
  limit = 100,
): Promise<{ trends: Record<string, unknown>; events: Array<Record<string, unknown>> }> {
  return apiRequest({ method: "GET", path: `/api/v1/agents/reinforcement?limit=${limit}` });
}

export async function getReinforcementHistoryDetailed(
  limit = 100,
): Promise<{
  trends: Record<string, unknown>;
  events: Array<Record<string, unknown>>;
  external_updates: Array<Record<string, unknown>>;
}> {
  return apiRequest({ method: "GET", path: `/api/v1/agents/reinforcement/history?limit=${limit}` });
}

export async function ingestOutcomes(body: {
  platform?: string;
  metrics?: Record<string, unknown>;
  workflow_run_id?: string;
  creator_id?: string;
  items?: Array<Record<string, unknown>>;
}): Promise<Record<string, unknown>> {
  return apiRequest({ method: "POST", path: "/api/v1/agents/outcomes/ingest", body });
}

export async function getContentOutcome(id: string): Promise<Record<string, unknown>> {
  return apiRequest({ method: "GET", path: `/api/v1/agents/outcomes/${id}` });
}

export async function getCreatorIntelligenceProfile(
  creatorId: string,
): Promise<Record<string, unknown>> {
  return apiRequest({ method: "GET", path: `/api/v1/agents/creator/profile/${creatorId}` });
}

export async function getAudienceInsights(creatorId: string): Promise<Record<string, unknown>> {
  return apiRequest({ method: "GET", path: `/api/v1/agents/audience/insights/${creatorId}` });
}

export async function getEvaluatorAccuracy(): Promise<Record<string, unknown>> {
  return apiRequest({ method: "GET", path: "/api/v1/agents/evaluator/accuracy" });
}

export async function getStrategyGenerations(
  limit = 50,
): Promise<{ generations: Array<Record<string, unknown>> }> {
  return apiRequest({ method: "GET", path: `/api/v1/agents/strategy/generations?limit=${limit}` });
}

export async function getBusinessIntelligence(): Promise<Record<string, unknown>> {
  return apiRequest({ method: "GET", path: "/api/v1/agents/business/intelligence" });
}

export async function getRoutingEffectiveness(): Promise<Record<string, unknown>> {
  return apiRequest({ method: "GET", path: "/api/v1/agents/routing/effectiveness" });
}

export async function getKnowledgeGraph(params?: {
  start_type?: string;
  start_id?: string;
  max_depth?: number;
}): Promise<Record<string, unknown>> {
  const qs = new URLSearchParams();
  if (params?.start_type) qs.set("start_type", params.start_type);
  if (params?.start_id) qs.set("start_id", params.start_id);
  if (params?.max_depth != null) qs.set("max_depth", String(params.max_depth));
  const q = qs.toString();
  return apiRequest({ method: "GET", path: `/api/v1/agents/knowledge/graph${q ? `?${q}` : ""}` });
}

export async function recoverAutonomousWorkflow(
  id: string,
  cancel = false,
  reroute = true,
): Promise<Record<string, unknown>> {
  return apiRequest({
    method: "POST",
    path: `/api/v1/agents/recover/${id}?cancel=${cancel}&reroute=${reroute}`,
  });
}

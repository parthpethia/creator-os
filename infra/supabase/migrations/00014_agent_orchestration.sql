-- 00014_agent_orchestration.sql
-- Sprint 8: Agent Orchestration Layer
-- Creates tables for workflow runs, agent tasks, memory, evaluation, tool executions, and traces.

-- ============================================================
-- EXTENSIONS
-- ============================================================

create extension if not exists vector with schema extensions;

-- ============================================================
-- ENUMS
-- ============================================================

DO $$ BEGIN
    CREATE TYPE workflow_state AS ENUM ('pending', 'running', 'paused', 'succeeded', 'failed', 'cancelled');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE agent_task_state AS ENUM ('pending', 'running', 'waiting_review', 'retrying', 'succeeded', 'failed', 'cancelled');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- ============================================================
-- TABLES
-- ============================================================

-- 1. workflow_runs: top-level workflow executions
create table if not exists public.workflow_runs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.users(id) on delete cascade,
    goal text not null,
    state workflow_state not null default 'pending',
    context jsonb not null default '{}',
    task_graph jsonb not null default '{}',
    outputs jsonb not null default '{}',
    error_message text,
    started_at timestamptz,
    completed_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

-- 2. agent_runs: individual agent executions (one per agent invocation)
create table if not exists public.agent_runs (
    id uuid primary key default gen_random_uuid(),
    workflow_run_id uuid references public.workflow_runs(id) on delete cascade,
    user_id uuid not null references public.users(id) on delete cascade,
    agent_type text not null,
    agent_id text not null,
    state agent_task_state not null default 'pending',
    input_data jsonb not null default '{}',
    output_data jsonb not null default '{}',
    confidence_score float,
    token_usage jsonb not null default '{}',
    duration_ms float,
    retries_used int not null default 0,
    max_retries int not null default 3,
    error_message text,
    started_at timestamptz,
    completed_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

-- 3. agent_tasks: individual tasks within a workflow (task graph nodes)
create table if not exists public.agent_tasks (
    id uuid primary key default gen_random_uuid(),
    workflow_run_id uuid not null references public.workflow_runs(id) on delete cascade,
    agent_run_id uuid references public.agent_runs(id) on delete set null,
    user_id uuid not null references public.users(id) on delete cascade,
    name text not null,
    agent_type text not null,
    state agent_task_state not null default 'pending',
    priority int not null default 0,
    input_data jsonb not null default '{}',
    result jsonb,
    dependencies uuid[] not null default '{}',
    retries int not null default 0,
    max_retries int not null default 3,
    timeout_seconds int not null default 300,
    error_message text,
    idempotency_key text,
    started_at timestamptz,
    completed_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint uq_agent_tasks_idempotency unique (idempotency_key)
);

-- 4. agent_memory: persistent memory entries for agents
create table if not exists public.agent_memory (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.users(id) on delete cascade,
    agent_id text not null,
    category text not null,
    content text not null,
    embedding vector(1536),
    importance_score float not null default 0.5,
    access_count int not null default 0,
    last_accessed_at timestamptz,
    metadata jsonb not null default '{}',
    expires_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

-- 5. evaluation_scores: quality evaluations of agent outputs
create table if not exists public.evaluation_scores (
    id uuid primary key default gen_random_uuid(),
    agent_run_id uuid not null references public.agent_runs(id) on delete cascade,
    workflow_run_id uuid references public.workflow_runs(id) on delete cascade,
    user_id uuid not null references public.users(id) on delete cascade,
    evaluator_type text not null,
    dimension text not null,
    score float not null,
    max_score float not null default 1.0,
    reasoning text,
    metadata jsonb not null default '{}',
    created_at timestamptz not null default now()
);

-- 6. tool_executions: log of every tool call made by agents
create table if not exists public.tool_executions (
    id uuid primary key default gen_random_uuid(),
    agent_run_id uuid not null references public.agent_runs(id) on delete cascade,
    workflow_run_id uuid references public.workflow_runs(id) on delete cascade,
    user_id uuid not null references public.users(id) on delete cascade,
    tool_name text not null,
    input_params jsonb not null default '{}',
    output_data jsonb,
    success boolean not null default true,
    error_message text,
    duration_ms float,
    tokens_used int,
    cost_estimate float,
    created_at timestamptz not null default now()
);

-- 7. retry_events: audit trail of all retry attempts
create table if not exists public.retry_events (
    id uuid primary key default gen_random_uuid(),
    agent_run_id uuid references public.agent_runs(id) on delete cascade,
    agent_task_id uuid references public.agent_tasks(id) on delete cascade,
    workflow_run_id uuid references public.workflow_runs(id) on delete cascade,
    user_id uuid not null references public.users(id) on delete cascade,
    attempt_number int not null,
    reason text not null,
    previous_state text,
    error_details jsonb,
    created_at timestamptz not null default now()
);

-- 8. execution_traces: full execution trace for replay/debugging
create table if not exists public.execution_traces (
    id uuid primary key default gen_random_uuid(),
    workflow_run_id uuid not null references public.workflow_runs(id) on delete cascade,
    user_id uuid not null references public.users(id) on delete cascade,
    trace_id text not null,
    event_type text not null,
    agent_id text,
    task_id uuid,
    data jsonb not null default '{}',
    timestamp timestamptz not null default now()
);

-- ============================================================
-- INDEXES
-- ============================================================

create index if not exists idx_workflow_runs_user_state on public.workflow_runs(user_id, state);
create index if not exists idx_workflow_runs_created on public.workflow_runs(created_at desc);

create index if not exists idx_agent_runs_workflow on public.agent_runs(workflow_run_id, state);
create index if not exists idx_agent_runs_user on public.agent_runs(user_id, created_at desc);
create index if not exists idx_agent_runs_agent_type on public.agent_runs(agent_type, state);

create index if not exists idx_agent_tasks_workflow on public.agent_tasks(workflow_run_id, state);
create index if not exists idx_agent_tasks_user on public.agent_tasks(user_id, created_at desc);
create index if not exists idx_agent_tasks_state on public.agent_tasks(state, priority desc);

create index if not exists idx_agent_memory_user_category on public.agent_memory(user_id, category);
create index if not exists idx_agent_memory_agent on public.agent_memory(agent_id, category);
create index if not exists idx_agent_memory_importance on public.agent_memory(importance_score desc);

create index if not exists idx_evaluation_scores_run on public.evaluation_scores(agent_run_id);
create index if not exists idx_evaluation_scores_workflow on public.evaluation_scores(workflow_run_id);

create index if not exists idx_tool_executions_run on public.tool_executions(agent_run_id);
create index if not exists idx_tool_executions_workflow on public.tool_executions(workflow_run_id);
create index if not exists idx_tool_executions_tool on public.tool_executions(tool_name, created_at desc);

create index if not exists idx_retry_events_run on public.retry_events(agent_run_id);
create index if not exists idx_retry_events_task on public.retry_events(agent_task_id);

create index if not exists idx_execution_traces_workflow on public.execution_traces(workflow_run_id, timestamp);
create index if not exists idx_execution_traces_trace_id on public.execution_traces(trace_id);
create index if not exists idx_execution_traces_event_type on public.execution_traces(event_type, timestamp desc);

-- ============================================================
-- ROW LEVEL SECURITY
-- ============================================================

alter table public.workflow_runs enable row level security;
alter table public.agent_runs enable row level security;
alter table public.agent_tasks enable row level security;
alter table public.agent_memory enable row level security;
alter table public.evaluation_scores enable row level security;
alter table public.tool_executions enable row level security;
alter table public.retry_events enable row level security;
alter table public.execution_traces enable row level security;

-- Policies: users can only access their own data
create policy "Users can view own workflow_runs"
    on public.workflow_runs for select using (auth.uid() = user_id);
create policy "Users can insert own workflow_runs"
    on public.workflow_runs for insert with check (auth.uid() = user_id);
create policy "Users can update own workflow_runs"
    on public.workflow_runs for update using (auth.uid() = user_id);

create policy "Users can view own agent_runs"
    on public.agent_runs for select using (auth.uid() = user_id);
create policy "Users can insert own agent_runs"
    on public.agent_runs for insert with check (auth.uid() = user_id);
create policy "Users can update own agent_runs"
    on public.agent_runs for update using (auth.uid() = user_id);

create policy "Users can view own agent_tasks"
    on public.agent_tasks for select using (auth.uid() = user_id);
create policy "Users can insert own agent_tasks"
    on public.agent_tasks for insert with check (auth.uid() = user_id);
create policy "Users can update own agent_tasks"
    on public.agent_tasks for update using (auth.uid() = user_id);

create policy "Users can view own agent_memory"
    on public.agent_memory for select using (auth.uid() = user_id);
create policy "Users can insert own agent_memory"
    on public.agent_memory for insert with check (auth.uid() = user_id);
create policy "Users can update own agent_memory"
    on public.agent_memory for update using (auth.uid() = user_id);
create policy "Users can delete own agent_memory"
    on public.agent_memory for delete using (auth.uid() = user_id);

create policy "Users can view own evaluation_scores"
    on public.evaluation_scores for select using (auth.uid() = user_id);
create policy "Users can insert own evaluation_scores"
    on public.evaluation_scores for insert with check (auth.uid() = user_id);

create policy "Users can view own tool_executions"
    on public.tool_executions for select using (auth.uid() = user_id);
create policy "Users can insert own tool_executions"
    on public.tool_executions for insert with check (auth.uid() = user_id);

create policy "Users can view own retry_events"
    on public.retry_events for select using (auth.uid() = user_id);
create policy "Users can insert own retry_events"
    on public.retry_events for insert with check (auth.uid() = user_id);

create policy "Users can view own execution_traces"
    on public.execution_traces for select using (auth.uid() = user_id);
create policy "Users can insert own execution_traces"
    on public.execution_traces for insert with check (auth.uid() = user_id);

-- ============================================================
-- UPDATED_AT TRIGGERS
-- ============================================================

create or replace function public.set_updated_at()
returns trigger as $$
begin
    new.updated_at = now();
    return new;
end;
$$ language plpgsql;

create trigger trg_workflow_runs_updated_at
    before update on public.workflow_runs
    for each row execute function public.set_updated_at();

create trigger trg_agent_runs_updated_at
    before update on public.agent_runs
    for each row execute function public.set_updated_at();

create trigger trg_agent_tasks_updated_at
    before update on public.agent_tasks
    for each row execute function public.set_updated_at();

create trigger trg_agent_memory_updated_at
    before update on public.agent_memory
    for each row execute function public.set_updated_at();

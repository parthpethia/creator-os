-- 00015_sprint9_collaboration.sql
-- Sprint 9: Autonomous Multi-Agent Collaboration
-- Adds tables for workflow approvals, inter-agent messages, model usage,
-- workflow templates, memory retrievals, policy decisions, and execution metrics.

-- ============================================================
-- ENUMS
-- ============================================================

DO $$ BEGIN
    CREATE TYPE workflow_approval_state AS ENUM (
        'pending', 'approved', 'rejected', 'expired', 'cancelled'
    );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE policy_outcome AS ENUM ('allow', 'deny', 'require_approval', 'escalate');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE review_decision AS ENUM ('APPROVED', 'REVISE', 'REJECT', 'ESCALATE');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE agent_message_type AS ENUM (
        'handoff',
        'request_review',
        'review_result',
        'revision_request',
        'revision_result',
        'escalation',
        'confidence_signal',
        'approval_request',
        'approval_decision',
        'system'
    );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- ============================================================
-- TABLES
-- ============================================================

-- 1. workflow_approvals: queue of human approval requests for paused workflows
create table if not exists public.workflow_approvals (
    id uuid primary key default gen_random_uuid(),
    workflow_run_id uuid not null references public.workflow_runs(id) on delete cascade,
    user_id uuid not null references public.users(id) on delete cascade,
    state workflow_approval_state not null default 'pending',
    requested_by text,
    requested_at timestamptz not null default now(),
    decided_by uuid references public.users(id) on delete set null,
    decided_at timestamptz,
    reason text,
    payload jsonb not null default '{}',
    feedback jsonb,
    expires_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

-- 2. agent_messages: structured inter-agent communication
create table if not exists public.agent_messages (
    id uuid primary key default gen_random_uuid(),
    workflow_run_id uuid not null references public.workflow_runs(id) on delete cascade,
    user_id uuid not null references public.users(id) on delete cascade,
    from_agent text not null,
    to_agent text not null,
    message_type agent_message_type not null,
    payload jsonb not null default '{}',
    correlation_id text,
    created_at timestamptz not null default now()
);

-- 3. model_usage: per-call LLM model usage and cost tracking
create table if not exists public.model_usage (
    id uuid primary key default gen_random_uuid(),
    workflow_run_id uuid references public.workflow_runs(id) on delete set null,
    agent_run_id uuid references public.agent_runs(id) on delete set null,
    user_id uuid not null references public.users(id) on delete cascade,
    provider text not null,
    model text not null,
    prompt_tokens int not null default 0,
    completion_tokens int not null default 0,
    total_tokens int generated always as (prompt_tokens + completion_tokens) stored,
    cost_usd numeric(10, 6) not null default 0,
    latency_ms float,
    fallback_from text,
    request_metadata jsonb not null default '{}',
    created_at timestamptz not null default now()
);

-- 4. workflow_templates: reusable workflow configurations
create table if not exists public.workflow_templates (
    id uuid primary key default gen_random_uuid(),
    template_id text not null unique,
    user_id uuid references public.users(id) on delete set null,
    name text not null,
    description text,
    agents text[] not null default '{}',
    tool_permissions text[] not null default '{}',
    memory_categories text[] not null default '{}',
    approval_required boolean not null default false,
    budget jsonb not null default '{}',
    thresholds jsonb not null default '{}',
    default_context jsonb not null default '{}',
    is_builtin boolean not null default false,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

-- 5. memory_retrievals: log of every memory retrieval done for an agent
create table if not exists public.memory_retrievals (
    id uuid primary key default gen_random_uuid(),
    workflow_run_id uuid references public.workflow_runs(id) on delete cascade,
    agent_run_id uuid references public.agent_runs(id) on delete cascade,
    user_id uuid not null references public.users(id) on delete cascade,
    creator_id uuid,
    trace_id text not null,
    query text not null,
    categories text[] not null default '{}',
    entry_count int not null default 0,
    influence_score float not null default 0,
    summary text,
    style_hints jsonb not null default '[]',
    success_patterns jsonb not null default '[]',
    failure_patterns jsonb not null default '[]',
    audience_hints jsonb not null default '[]',
    retrieved_at timestamptz not null default now()
);

-- 6. policy_decisions: audit trail of every PolicyEngine.evaluate call
create table if not exists public.policy_decisions (
    id uuid primary key default gen_random_uuid(),
    workflow_run_id uuid references public.workflow_runs(id) on delete cascade,
    user_id uuid not null references public.users(id) on delete cascade,
    agent_id text,
    action text not null,
    outcome policy_outcome not null,
    reason text,
    metadata jsonb not null default '{}',
    created_at timestamptz not null default now()
);

-- 7. execution_metrics: rolling SLA tracking samples
create table if not exists public.execution_metrics (
    id uuid primary key default gen_random_uuid(),
    workflow_run_id uuid references public.workflow_runs(id) on delete set null,
    user_id uuid references public.users(id) on delete cascade,
    state text not null,
    duration_ms float not null default 0,
    revisions int not null default 0,
    tokens int not null default 0,
    cost_usd numeric(10, 6) not null default 0,
    metric_metadata jsonb not null default '{}',
    captured_at timestamptz not null default now()
);

-- 8. review_verdicts: persisted reviewer outputs in the autonomous revision loop
create table if not exists public.review_verdicts (
    id uuid primary key default gen_random_uuid(),
    workflow_run_id uuid not null references public.workflow_runs(id) on delete cascade,
    agent_run_id uuid references public.agent_runs(id) on delete set null,
    user_id uuid not null references public.users(id) on delete cascade,
    decision review_decision not null,
    overall_score float not null default 0,
    confidence float not null default 0,
    revision_count int not null default 0,
    issues jsonb not null default '[]',
    suggestions jsonb not null default '[]',
    reasoning text,
    metadata jsonb not null default '{}',
    created_at timestamptz not null default now()
);

-- ============================================================
-- INDEXES
-- ============================================================

create index if not exists idx_workflow_approvals_user_state on public.workflow_approvals(user_id, state);
create index if not exists idx_workflow_approvals_workflow on public.workflow_approvals(workflow_run_id);
create index if not exists idx_workflow_approvals_pending on public.workflow_approvals(state, requested_at desc) where state = 'pending';

create index if not exists idx_agent_messages_workflow on public.agent_messages(workflow_run_id, created_at);
create index if not exists idx_agent_messages_user on public.agent_messages(user_id, created_at desc);
create index if not exists idx_agent_messages_type on public.agent_messages(message_type, created_at desc);

create index if not exists idx_model_usage_user on public.model_usage(user_id, created_at desc);
create index if not exists idx_model_usage_workflow on public.model_usage(workflow_run_id);
create index if not exists idx_model_usage_provider_model on public.model_usage(provider, model, created_at desc);

create index if not exists idx_workflow_templates_user on public.workflow_templates(user_id);
create index if not exists idx_workflow_templates_template_id on public.workflow_templates(template_id);

create index if not exists idx_memory_retrievals_workflow on public.memory_retrievals(workflow_run_id);
create index if not exists idx_memory_retrievals_creator on public.memory_retrievals(creator_id, retrieved_at desc);
create index if not exists idx_memory_retrievals_user on public.memory_retrievals(user_id, retrieved_at desc);

create index if not exists idx_policy_decisions_workflow on public.policy_decisions(workflow_run_id, created_at desc);
create index if not exists idx_policy_decisions_outcome on public.policy_decisions(outcome, created_at desc);
create index if not exists idx_policy_decisions_user on public.policy_decisions(user_id, created_at desc);

create index if not exists idx_execution_metrics_user on public.execution_metrics(user_id, captured_at desc);
create index if not exists idx_execution_metrics_state on public.execution_metrics(state, captured_at desc);

create index if not exists idx_review_verdicts_workflow on public.review_verdicts(workflow_run_id, created_at desc);
create index if not exists idx_review_verdicts_decision on public.review_verdicts(decision, created_at desc);
create index if not exists idx_review_verdicts_user on public.review_verdicts(user_id, created_at desc);

-- ============================================================
-- ROW LEVEL SECURITY
-- ============================================================

alter table public.workflow_approvals enable row level security;
alter table public.agent_messages enable row level security;
alter table public.model_usage enable row level security;
alter table public.workflow_templates enable row level security;
alter table public.memory_retrievals enable row level security;
alter table public.policy_decisions enable row level security;
alter table public.execution_metrics enable row level security;
alter table public.review_verdicts enable row level security;

-- workflow_approvals policies
create policy "Users view own workflow_approvals"
    on public.workflow_approvals for select using (auth.uid() = user_id);
create policy "Users insert own workflow_approvals"
    on public.workflow_approvals for insert with check (auth.uid() = user_id);
create policy "Users update own workflow_approvals"
    on public.workflow_approvals for update using (auth.uid() = user_id);

-- agent_messages policies
create policy "Users view own agent_messages"
    on public.agent_messages for select using (auth.uid() = user_id);
create policy "Users insert own agent_messages"
    on public.agent_messages for insert with check (auth.uid() = user_id);

-- model_usage policies
create policy "Users view own model_usage"
    on public.model_usage for select using (auth.uid() = user_id);
create policy "Users insert own model_usage"
    on public.model_usage for insert with check (auth.uid() = user_id);

-- workflow_templates: users can read all builtins + their own customs
create policy "Users view workflow_templates"
    on public.workflow_templates for select using (is_builtin or auth.uid() = user_id);
create policy "Users insert own workflow_templates"
    on public.workflow_templates for insert with check (auth.uid() = user_id);
create policy "Users update own workflow_templates"
    on public.workflow_templates for update using (auth.uid() = user_id and not is_builtin);
create policy "Users delete own workflow_templates"
    on public.workflow_templates for delete using (auth.uid() = user_id and not is_builtin);

-- memory_retrievals policies
create policy "Users view own memory_retrievals"
    on public.memory_retrievals for select using (auth.uid() = user_id);
create policy "Users insert own memory_retrievals"
    on public.memory_retrievals for insert with check (auth.uid() = user_id);

-- policy_decisions policies
create policy "Users view own policy_decisions"
    on public.policy_decisions for select using (auth.uid() = user_id);
create policy "Users insert own policy_decisions"
    on public.policy_decisions for insert with check (auth.uid() = user_id);

-- execution_metrics policies
create policy "Users view own execution_metrics"
    on public.execution_metrics for select using (auth.uid() is null or auth.uid() = user_id);
create policy "Users insert own execution_metrics"
    on public.execution_metrics for insert with check (auth.uid() is null or auth.uid() = user_id);

-- review_verdicts policies
create policy "Users view own review_verdicts"
    on public.review_verdicts for select using (auth.uid() = user_id);
create policy "Users insert own review_verdicts"
    on public.review_verdicts for insert with check (auth.uid() = user_id);

-- ============================================================
-- UPDATED_AT TRIGGERS
-- ============================================================

create trigger trg_workflow_approvals_updated_at
    before update on public.workflow_approvals
    for each row execute function public.set_updated_at();

create trigger trg_workflow_templates_updated_at
    before update on public.workflow_templates
    for each row execute function public.set_updated_at();

-- ============================================================
-- SEED BUILT-IN TEMPLATES
-- ============================================================

insert into public.workflow_templates (
    template_id, name, description, agents, tool_permissions, memory_categories,
    approval_required, budget, thresholds, default_context, is_builtin
) values
(
    'viral_content_pipeline',
    'Viral Content Pipeline',
    'Full pipeline optimized for short-form virality on TikTok/Reels/Shorts.',
    array['strategist','trend_analyst','scriptwriter','reviewer','memory_agent'],
    array['all'],
    array['creator_style','audience','content_patterns','quality_feedback','trends','strategy'],
    false,
    '{"max_revisions": 4, "max_tool_calls": 300, "max_tokens": 200000, "max_cost_usd": 1.5}',
    '{"approve_min": 0.82, "revise_min": 0.55, "reject_below": 0.35, "max_revisions": 4}',
    '{"platform": "tiktok", "viral_optimization": true}',
    true
),
(
    'trend_research_pipeline',
    'Trend Research Pipeline',
    'Deep trend discovery and opportunity expansion without content generation.',
    array['strategist','trend_analyst','memory_agent'],
    array['all'],
    array['trends','strategy','audience'],
    false,
    '{"max_revisions": 1, "max_tool_calls": 200, "max_tokens": 100000, "max_cost_usd": 0.5}',
    '{"approve_min": 0.7, "revise_min": 0.5, "reject_below": 0.3, "max_revisions": 1}',
    '{"focus": "trend_intelligence"}',
    true
),
(
    'script_optimization_pipeline',
    'Script Optimization Pipeline',
    'Iteratively refine an existing script with reviewer-led revisions.',
    array['reviewer','scriptwriter','memory_agent'],
    array['all'],
    array['content_patterns','quality_feedback','creator_style'],
    false,
    '{"max_revisions": 5, "max_tool_calls": 400, "max_tokens": 250000, "max_cost_usd": 2.0}',
    '{"approve_min": 0.85, "revise_min": 0.6, "reject_below": 0.4, "max_revisions": 5}',
    '{"mode": "improve"}',
    true
),
(
    'multi_platform_repurposing',
    'Multi-Platform Repurposing',
    'Take one piece of content and adapt it for multiple platforms.',
    array['strategist','scriptwriter','reviewer','memory_agent'],
    array['all'],
    array['content_patterns','creator_style','quality_feedback'],
    false,
    '{"max_revisions": 3, "max_tool_calls": 300, "max_tokens": 200000, "max_cost_usd": 1.5}',
    '{"approve_min": 0.78, "revise_min": 0.55, "reject_below": 0.35, "max_revisions": 3}',
    '{"platforms": ["tiktok","shorts","reels","long_form"]}',
    true
),
(
    'creator_growth_strategy',
    'Creator Growth Strategy',
    'Strategic growth plan informed by trends, audience, and historical performance.',
    array['strategist','trend_analyst','memory_agent'],
    array['all'],
    array['strategy','audience','trends','creator_style'],
    true,
    '{"max_revisions": 2, "max_tool_calls": 200, "max_tokens": 150000, "max_cost_usd": 1.0}',
    '{"approve_min": 0.75, "revise_min": 0.55, "reject_below": 0.35, "max_revisions": 2}',
    '{"focus": "growth_strategy"}',
    true
)
on conflict (template_id) do nothing;

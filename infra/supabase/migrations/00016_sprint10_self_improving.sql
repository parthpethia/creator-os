-- 00016_sprint10_self_improving.sql
-- Sprint 10: Replay, forking, learning, cost governance, feedback

DO $$ BEGIN
    CREATE TYPE workflow_branch_kind AS ENUM ('original', 'fork', 'replay');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

create table if not exists public.workflow_versions (
    id uuid primary key default gen_random_uuid(),
    workflow_run_id uuid not null,
    user_id uuid references public.users(id) on delete cascade,
    version_number int not null default 1,
    label text,
    snapshot_id uuid,
    metadata jsonb not null default '{}',
    created_at timestamptz not null default now(),
    unique (workflow_run_id, version_number)
);

create table if not exists public.workflow_snapshots (
    id uuid primary key default gen_random_uuid(),
    workflow_run_id uuid not null,
    user_id uuid references public.users(id) on delete cascade,
    version_id uuid references public.workflow_versions(id) on delete set null,
    goal text not null,
    state text not null,
    context jsonb not null default '{}',
    final_output jsonb,
    events jsonb not null default '[]',
    messages jsonb not null default '[]',
    budget jsonb not null default '{}',
    thresholds jsonb not null default '{}',
    lineage jsonb not null default '{}',
    captured_at timestamptz not null default now()
);

create table if not exists public.workflow_branches (
    id uuid primary key default gen_random_uuid(),
    root_workflow_run_id uuid not null,
    parent_workflow_run_id uuid,
    child_workflow_run_id uuid not null,
    user_id uuid references public.users(id) on delete cascade,
    branch_kind workflow_branch_kind not null default 'fork',
    fork_from_event_index int,
    overrides jsonb not null default '{}',
    created_at timestamptz not null default now()
);

create table if not exists public.execution_diffs (
    id uuid primary key default gen_random_uuid(),
    base_snapshot_id uuid not null references public.workflow_snapshots(id) on delete cascade,
    compare_snapshot_id uuid not null references public.workflow_snapshots(id) on delete cascade,
    user_id uuid references public.users(id) on delete cascade,
    diff_summary jsonb not null default '{}',
    event_diff jsonb not null default '{}',
    output_diff jsonb not null default '{}',
    cost_delta_usd numeric(10, 6) not null default 0,
    quality_delta float,
    created_at timestamptz not null default now()
);

create table if not exists public.execution_outcomes (
    id uuid primary key default gen_random_uuid(),
    workflow_run_id uuid not null,
    user_id uuid references public.users(id) on delete cascade,
    creator_id uuid,
    outcome text not null,
    approval_decision text,
    revision_count int not null default 0,
    overall_score float,
    engagement_score float,
    virality_score float,
    cost_usd numeric(10, 6) not null default 0,
    tokens int not null default 0,
    metadata jsonb not null default '{}',
    recorded_at timestamptz not null default now()
);

create table if not exists public.creator_feedback (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.users(id) on delete cascade,
    creator_id uuid,
    workflow_run_id uuid,
    rating float check (rating >= 0 and rating <= 5),
    feedback_type text not null default 'manual',
    metrics jsonb not null default '{}',
    comment text,
    created_at timestamptz not null default now()
);

create index if not exists idx_workflow_snapshots_run on public.workflow_snapshots(workflow_run_id, captured_at desc);
create index if not exists idx_workflow_branches_root on public.workflow_branches(root_workflow_run_id);
create index if not exists idx_workflow_branches_child on public.workflow_branches(child_workflow_run_id);
create index if not exists idx_execution_diffs_base on public.execution_diffs(base_snapshot_id);
create index if not exists idx_execution_outcomes_run on public.execution_outcomes(workflow_run_id);
create index if not exists idx_execution_outcomes_creator on public.execution_outcomes(creator_id, recorded_at desc);
create index if not exists idx_creator_feedback_workflow on public.creator_feedback(workflow_run_id);

alter table public.workflow_versions enable row level security;
alter table public.workflow_snapshots enable row level security;
alter table public.workflow_branches enable row level security;
alter table public.execution_diffs enable row level security;
alter table public.execution_outcomes enable row level security;
alter table public.creator_feedback enable row level security;

create policy "Users view own workflow_snapshots"
    on public.workflow_snapshots for select using (auth.uid() = user_id);
create policy "Users insert own workflow_snapshots"
    on public.workflow_snapshots for insert with check (auth.uid() = user_id);

create policy "Users view own workflow_branches"
    on public.workflow_branches for select using (auth.uid() = user_id);
create policy "Users insert own workflow_branches"
    on public.workflow_branches for insert with check (auth.uid() = user_id);

create policy "Users view own execution_outcomes"
    on public.execution_outcomes for select using (auth.uid() = user_id);
create policy "Users insert own execution_outcomes"
    on public.execution_outcomes for insert with check (auth.uid() = user_id);

create policy "Users manage own creator_feedback"
    on public.creator_feedback for all using (auth.uid() = user_id);

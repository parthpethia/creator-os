-- 00018_sprint12_external_learning.sql
-- Sprint 12: External metrics, creator/audience intelligence, outcome-grounded learning

DO $$ BEGIN
    CREATE TYPE content_lifecycle_status AS ENUM (
        'generated', 'approved', 'published', 'metrics_pending', 'metrics_collected', 'closed'
    );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE platform_metric_source AS ENUM (
        'tiktok', 'youtube_shorts', 'instagram_reels', 'manual', 'approval', 'internal'
    );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- Adaptive agent-side creator intelligence (distinct from DNA creator_profiles)
create table if not exists public.creator_intelligence_profiles (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.users(id) on delete cascade,
    creator_id uuid,
    preferences jsonb not null default '{}',
    preference_graph jsonb not null default '{}',
    evolution_history jsonb not null default '[]',
    platform_strengths jsonb not null default '{}',
    strategy_adaptation jsonb not null default '{}',
    similarity_cluster text,
    calibration jsonb not null default '{}',
    lineage jsonb not null default '{}',
    version int not null default 1,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.audience_profiles (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.users(id) on delete cascade,
    creator_id uuid,
    segments jsonb not null default '[]',
    embedding_profile jsonb not null default '{}',
    retention_patterns jsonb not null default '{}',
    engagement_clusters jsonb not null default '[]',
    trend_affinity jsonb not null default '{}',
    adaptation_score float not null default 0.5,
    alignment_metrics jsonb not null default '{}',
    lineage jsonb not null default '{}',
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.content_outcomes (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    workflow_run_id uuid,
    creator_id uuid,
    content_id text,
    lifecycle_status content_lifecycle_status not null default 'generated',
    platform platform_metric_source,
    predicted_engagement jsonb not null default '{}',
    actual_engagement jsonb not null default '{}',
    publish_context jsonb not null default '{}',
    trend_timing jsonb not null default '{}',
    engagement_velocity jsonb not null default '{}',
    attribution jsonb not null default '{}',
    lineage jsonb not null default '{}',
    published_at timestamptz,
    metrics_collected_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.platform_metrics (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    content_outcome_id uuid references public.content_outcomes(id) on delete cascade,
    workflow_run_id uuid,
    platform platform_metric_source not null,
    snapshot_at timestamptz not null default now(),
    is_reconciled boolean not null default false,
    impressions bigint not null default 0,
    views bigint not null default 0,
    watch_duration_ms bigint not null default 0,
    avg_watch_pct float,
    ctr float,
    shares bigint not null default 0,
    saves bigint not null default 0,
    comments bigint not null default 0,
    conversions float not null default 0,
    creator_edits int not null default 0,
    approval_events jsonb not null default '[]',
    normalized jsonb not null default '{}',
    raw_payload jsonb not null default '{}',
    lineage jsonb not null default '{}',
    created_at timestamptz not null default now()
);

create table if not exists public.retention_curves (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    platform_metric_id uuid references public.platform_metrics(id) on delete cascade,
    content_outcome_id uuid references public.content_outcomes(id) on delete cascade,
    curve_points jsonb not null default '[]',
    avg_retention float,
    drop_off_seconds jsonb not null default '[]',
    lineage jsonb not null default '{}',
    recorded_at timestamptz not null default now()
);

create table if not exists public.reinforcement_updates (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    workflow_run_id uuid,
    strategy_id uuid references public.execution_strategies(id) on delete set null,
    content_outcome_id uuid references public.content_outcomes(id) on delete set null,
    reward float not null,
    penalty float not null default 0,
    confidence float not null default 0.5,
    confidence_decay float not null default 1.0,
    attribution jsonb not null default '{}',
    signals jsonb not null default '{}',
    delayed boolean not null default false,
    processed_at timestamptz not null default now(),
    lineage jsonb not null default '{}'
);

create table if not exists public.strategy_generations (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    parent_strategy_id uuid references public.execution_strategies(id) on delete set null,
    child_strategy_id uuid references public.execution_strategies(id) on delete set null,
    generation int not null default 1,
    mutation_type text not null,
    safety_score float not null default 1.0,
    evolutionary_score float,
    outcome_grounded boolean not null default false,
    metadata jsonb not null default '{}',
    lineage jsonb not null default '{}',
    created_at timestamptz not null default now()
);

create table if not exists public.evaluator_accuracy (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    content_outcome_id uuid references public.content_outcomes(id) on delete set null,
    dimension text not null,
    predicted_score float not null,
    actual_score float not null,
    error float not null,
    calibration_delta float,
    drift_detected boolean not null default false,
    reliability_score float not null default 0.5,
    metadata jsonb not null default '{}',
    recorded_at timestamptz not null default now()
);

create table if not exists public.optimization_audits (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    job_name text not null,
    status text not null default 'completed',
    actions jsonb not null default '[]',
    rollback_snapshot jsonb,
    metrics_before jsonb not null default '{}',
    metrics_after jsonb not null default '{}',
    safety_score float,
    recorded_at timestamptz not null default now()
);

create index if not exists idx_content_outcomes_run on public.content_outcomes(workflow_run_id, lifecycle_status);
create index if not exists idx_platform_metrics_outcome on public.platform_metrics(content_outcome_id, snapshot_at desc);
create index if not exists idx_reinforcement_updates_run on public.reinforcement_updates(workflow_run_id, processed_at desc);
create index if not exists idx_evaluator_accuracy_dim on public.evaluator_accuracy(dimension, recorded_at desc);
create index if not exists idx_creator_intel_user on public.creator_intelligence_profiles(user_id, updated_at desc);

alter table public.creator_intelligence_profiles enable row level security;
alter table public.audience_profiles enable row level security;
alter table public.content_outcomes enable row level security;
alter table public.platform_metrics enable row level security;
alter table public.retention_curves enable row level security;
alter table public.reinforcement_updates enable row level security;
alter table public.strategy_generations enable row level security;
alter table public.evaluator_accuracy enable row level security;
alter table public.optimization_audits enable row level security;

create policy "Users manage own creator_intelligence_profiles"
    on public.creator_intelligence_profiles for all using (auth.uid() = user_id);
create policy "Users manage own audience_profiles"
    on public.audience_profiles for all using (auth.uid() = user_id);
create policy "Users manage own content_outcomes"
    on public.content_outcomes for all using (auth.uid() = user_id);
create policy "Users view own platform_metrics"
    on public.platform_metrics for select using (auth.uid() = user_id);
create policy "Users view own retention_curves"
    on public.retention_curves for select using (auth.uid() = user_id);
create policy "Users view own reinforcement_updates"
    on public.reinforcement_updates for select using (auth.uid() = user_id);
create policy "Users view own strategy_generations"
    on public.strategy_generations for select using (auth.uid() = user_id);
create policy "Users view own evaluator_accuracy"
    on public.evaluator_accuracy for select using (auth.uid() = user_id);
create policy "Users view own optimization_audits"
    on public.optimization_audits for select using (auth.uid() = user_id);

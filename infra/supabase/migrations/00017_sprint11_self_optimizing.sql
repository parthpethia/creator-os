-- 00017_sprint11_self_optimizing.sql
-- Sprint 11: Execution strategies, reinforcement, experiments, routing, knowledge graph

DO $$ BEGIN
    CREATE TYPE strategy_status AS ENUM ('active', 'experimental', 'archived', 'quarantined');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE experiment_status AS ENUM ('draft', 'running', 'completed', 'rolled_back', 'promoted');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

create table if not exists public.execution_strategies (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    name text not null,
    slug text not null,
    status strategy_status not null default 'active',
    version int not null default 1,
    parent_strategy_id uuid references public.execution_strategies(id) on delete set null,
    config jsonb not null default '{}',
    effectiveness_score float not null default 0.5,
    sample_size int not null default 0,
    lineage jsonb not null default '{}',
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (user_id, slug, version)
);

create table if not exists public.strategy_rankings (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    strategy_id uuid not null references public.execution_strategies(id) on delete cascade,
    rank_position int not null,
    score float not null,
    window_label text not null default '7d',
    metrics jsonb not null default '{}',
    computed_at timestamptz not null default now()
);

create table if not exists public.strategy_experiments (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    name text not null,
    status experiment_status not null default 'draft',
    baseline_strategy_id uuid references public.execution_strategies(id) on delete set null,
    challenger_strategy_id uuid references public.execution_strategies(id) on delete set null,
    isolation_key text,
    confidence_threshold float not null default 0.95,
    min_sample_size int not null default 10,
    rollout_percent float not null default 0.1 check (rollout_percent >= 0 and rollout_percent <= 1),
    results jsonb not null default '{}',
    lineage jsonb not null default '{}',
    started_at timestamptz,
    completed_at timestamptz,
    created_at timestamptz not null default now()
);

create table if not exists public.reinforcement_events (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    workflow_run_id uuid,
    strategy_id uuid references public.execution_strategies(id) on delete set null,
    reward float not null,
    penalty float not null default 0,
    confidence float not null default 0.5,
    window_label text not null default 'rolling_30',
    signals jsonb not null default '{}',
    recorded_at timestamptz not null default now()
);

create table if not exists public.routing_effectiveness (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    task_type text not null,
    provider text not null,
    model text not null,
    calls int not null default 0,
    successes int not null default 0,
    retries int not null default 0,
    avg_latency_ms float,
    avg_cost_usd float,
    review_success_rate float,
    reputation_score float not null default 0.5,
    metadata jsonb not null default '{}',
    updated_at timestamptz not null default now(),
    unique (user_id, task_type, provider, model)
);

create table if not exists public.memory_relationships (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    source_memory_id text not null,
    target_memory_id text not null,
    relationship_type text not null,
    weight float not null default 1.0,
    trust float not null default 0.5,
    metadata jsonb not null default '{}',
    created_at timestamptz not null default now(),
    unique (user_id, source_memory_id, target_memory_id, relationship_type)
);

create table if not exists public.orchestration_optimizations (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    workflow_run_id uuid,
    strategy_id uuid references public.execution_strategies(id) on delete set null,
    snapshot jsonb not null default '{}',
    planning_weights jsonb not null default '{}',
    effectiveness_delta float,
    recorded_at timestamptz not null default now()
);

create table if not exists public.autonomous_recoveries (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    workflow_run_id uuid not null,
    recovery_action text not null,
    reliability_score float,
    strategy_id uuid references public.execution_strategies(id) on delete set null,
    details jsonb not null default '{}',
    recovered_at timestamptz not null default now()
);

create table if not exists public.knowledge_graph_edges (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    source_type text not null,
    source_id text not null,
    target_type text not null,
    target_id text not null,
    edge_type text not null,
    weight float not null default 1.0,
    metadata jsonb not null default '{}',
    created_at timestamptz not null default now()
);

create index if not exists idx_execution_strategies_status on public.execution_strategies(status, effectiveness_score desc);
create index if not exists idx_strategy_experiments_status on public.strategy_experiments(status, created_at desc);
create index if not exists idx_reinforcement_events_run on public.reinforcement_events(workflow_run_id, recorded_at desc);
create index if not exists idx_routing_effectiveness_task on public.routing_effectiveness(task_type, reputation_score desc);
create index if not exists idx_knowledge_graph_source on public.knowledge_graph_edges(source_type, source_id);
create index if not exists idx_knowledge_graph_target on public.knowledge_graph_edges(target_type, target_id);

alter table public.execution_strategies enable row level security;
alter table public.strategy_rankings enable row level security;
alter table public.strategy_experiments enable row level security;
alter table public.reinforcement_events enable row level security;
alter table public.routing_effectiveness enable row level security;
alter table public.memory_relationships enable row level security;
alter table public.orchestration_optimizations enable row level security;
alter table public.autonomous_recoveries enable row level security;
alter table public.knowledge_graph_edges enable row level security;

create policy "Users manage own execution_strategies"
    on public.execution_strategies for all using (auth.uid() = user_id);
create policy "Users view own strategy_rankings"
    on public.strategy_rankings for select using (auth.uid() = user_id);
create policy "Users manage own strategy_experiments"
    on public.strategy_experiments for all using (auth.uid() = user_id);
create policy "Users view own reinforcement_events"
    on public.reinforcement_events for select using (auth.uid() = user_id);
create policy "Users view own routing_effectiveness"
    on public.routing_effectiveness for select using (auth.uid() = user_id);
create policy "Users manage own knowledge_graph_edges"
    on public.knowledge_graph_edges for all using (auth.uid() = user_id);

-- ============================================================================
-- Migration 00022: Creator Intelligence v2, Evidence Engine, Attribution & Learning Loop
-- Canonical tables for Evidence, Patterns, Proposals, Feedback & Attribution
-- ============================================================================

-- 1. creator_evidence — First-class traceable evidence observations
create table if not exists public.creator_evidence (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  source_type text not null,                     -- CONTENT|PERFORMANCE_SNAPSHOT|CREATOR_FEEDBACK|SCRIPT|IDEA|AUDIENCE_SIGNAL|TREND
  source_id text not null,                       -- ID of source record (e.g. social_content_id)
  metric text not null,                          -- views|retention|engagement|watch_time|shares|saves|ctr
  metric_value numeric not null,
  baseline_value numeric not null,
  comparison_value numeric,
  relative_delta numeric not null,               -- e.g. +0.31 for +31%, -0.25 for -25%
  observation_count int not null default 1,
  time_window text,                              -- e.g. 30d, 90d, all_time
  platform text not null default 'all',          -- youtube|instagram|tiktok|x|linkedin|all
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

-- 2. creator_patterns — Normalized detected behavioral & performance patterns
create table if not exists public.creator_patterns (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  pattern_type text not null,                    -- TOPIC|HOOK|FORMAT|LENGTH|TIMING|CTA|STYLE|AUDIENCE|NEGATIVE
  pattern_key text not null,                     -- Unique key e.g. hook:question, topic:saas_pricing
  statement text not null,                       -- Human readable summary
  direction text not null default 'POSITIVE',    -- POSITIVE|NEGATIVE|NEUTRAL
  strength numeric not null default 1.0,         -- Multiplier vs baseline (e.g. 1.31 = 1.31x)
  confidence numeric not null default 0.5,       -- 0.0 to 1.0
  observation_count int not null default 0,
  status text not null default 'EMERGING',       -- EMERGING|OBSERVED|STRONG|DISPUTED|WEAKENING|REJECTED
  evidence_ids uuid[] not null default '{}',
  source_content_ids text[] not null default '{}',
  platform text not null default 'all',
  first_observed_at timestamptz not null default now(),
  last_observed_at timestamptz not null default now(),
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (user_id, pattern_key)
);

-- 3. learning_proposals — Creator approval gate before DNA updates
create table if not exists public.learning_proposals (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  pattern_id uuid references public.creator_patterns(id) on delete cascade,
  proposal_text text not null,
  suggested_action text not null,
  status text not null default 'PENDING',        -- PENDING|APPROVED|DISMISSED
  evidence_summary jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  reviewed_at timestamptz
);

-- 4. idea_feedback — Structured creator feedback influencing recommendations
create table if not exists public.idea_feedback (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  idea_id text not null,
  action text not null,                          -- SAVE|REJECT|NOT_MY_STYLE|ALREADY_COVERED|NOT_RELEVANT|TOO_DIFFICULT|MORE_LIKE_THIS|LESS_LIKE_THIS
  notes text,
  created_at timestamptz not null default now()
);

-- 5. creator_learning_runs — Auditable history of intelligence/learning executions
create table if not exists public.creator_learning_runs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  started_at timestamptz not null default now(),
  completed_at timestamptz,
  observations_processed int not null default 0,
  patterns_created int not null default 0,
  patterns_updated int not null default 0,
  proposals_created int not null default 0,
  status text not null default 'RUNNING',        -- RUNNING|COMPLETED|FAILED
  error_message text
);

-- 6. Schema extensions for Attribution & Outcomes
alter table public.creator_dna_versions
  add column if not exists patterns jsonb not null default '[]'::jsonb,
  add column if not exists active_strategy jsonb not null default '[]'::jsonb,
  add column if not exists change_reason text;

alter table public.generated_scripts
  add column if not exists social_content_id uuid references public.social_content(id) on delete set null,
  add column if not exists publication_status text not null default 'DRAFT',
  add column if not exists published_at timestamptz,
  add column if not exists external_url text;

alter table public.social_content
  add column if not exists generated_script_id uuid references public.generated_scripts(id) on delete set null,
  add column if not exists attribution_method text;

alter table public.generated_ideas
  add column if not exists outcome_status text not null default 'GENERATED',
  add column if not exists supporting_evidence jsonb not null default '[]'::jsonb,
  add column if not exists creator_fit_score numeric,
  add column if not exists evidence_strength numeric;

-- ============================================================================
-- Indexes for High Performance
-- ============================================================================
create index if not exists idx_creator_evidence_user_metric
  on public.creator_evidence (user_id, metric, created_at desc);

create index if not exists idx_creator_evidence_source
  on public.creator_evidence (source_id);

create index if not exists idx_creator_patterns_user_status
  on public.creator_patterns (user_id, status);

create index if not exists idx_creator_patterns_user_dir
  on public.creator_patterns (user_id, direction, strength desc);

create index if not exists idx_learning_proposals_user_status
  on public.learning_proposals (user_id, status);

create index if not exists idx_idea_feedback_user_idea
  on public.idea_feedback (user_id, idea_id);

create index if not exists idx_social_content_script_id
  on public.social_content (generated_script_id);

create index if not exists idx_generated_scripts_content_id
  on public.generated_scripts (social_content_id);

-- ============================================================================
-- Triggers for updated_at
-- ============================================================================
drop trigger if exists trg_creator_patterns_updated_at on public.creator_patterns;
create trigger trg_creator_patterns_updated_at
  before update on public.creator_patterns
  for each row execute function public.set_updated_at();

-- ============================================================================
-- Row Level Security (RLS)
-- ============================================================================
alter table public.creator_evidence enable row level security;
alter table public.creator_patterns enable row level security;
alter table public.learning_proposals enable row level security;
alter table public.idea_feedback enable row level security;
alter table public.creator_learning_runs enable row level security;

-- Evidence: Users can only access their own evidence
drop policy if exists creator_evidence_owner_access on public.creator_evidence;
create policy creator_evidence_owner_access on public.creator_evidence
  for all using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- Patterns: Users can only access their own patterns
drop policy if exists creator_patterns_owner_access on public.creator_patterns;
create policy creator_patterns_owner_access on public.creator_patterns
  for all using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- Proposals: Users can only access their own proposals
drop policy if exists learning_proposals_owner_access on public.learning_proposals;
create policy learning_proposals_owner_access on public.learning_proposals
  for all using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- Feedback: Users can only access their own feedback
drop policy if exists idea_feedback_owner_access on public.idea_feedback;
create policy idea_feedback_owner_access on public.idea_feedback
  for all using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- Learning runs: Users can only access their own learning runs
drop policy if exists creator_learning_runs_owner_access on public.creator_learning_runs;
create policy creator_learning_runs_owner_access on public.creator_learning_runs
  for all using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- ============================================================================
-- CreatorOS Canonical Database Bootstrap Schema (Supabase PostgreSQL)
-- ============================================================================
-- Consolidated single DDL setup script containing all extensions, core tables,
-- performance loop, trend intelligence, agent orchestration, collaboration,
-- self-improving versioning, reinforcement learning, and platform connections.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 0. Extensions & Helper Functions
-- ----------------------------------------------------------------------------
do $$
begin
  create schema if not exists auth;
  create table if not exists auth.users (
    id uuid primary key default gen_random_uuid(),
    email text
  );
  execute 'create or replace function auth.uid() returns uuid language sql stable as $fn$ select nullif(current_setting(''request.jwt.claim.sub'', true), '''')::uuid; $fn$';
exception
  when insufficient_privilege then null;
  when duplicate_table then null;
  when duplicate_object then null;
  when others then null;
end $$;



create extension if not exists pgcrypto;
create schema if not exists extensions;
create extension if not exists pg_trgm with schema extensions;
create extension if not exists vector with schema public;


-- Generic updated_at trigger helper function with explicit search_path
create or replace function public.set_updated_at()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

-- ----------------------------------------------------------------------------
-- 1. Core Profile & Content Tables
-- ----------------------------------------------------------------------------

-- 1.1 users
create table if not exists public.users (
  id uuid primary key references auth.users(id) on delete cascade,
  email text not null unique,
  display_name text,
  primary_platform text,
  primary_niche text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 1.2 creator_profiles
create table if not exists public.creator_profiles (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  content_style text not null default 'mixed',
  tone_summary text,
  hook_style text,
  pacing_style text,
  cta_behavior text,
  dna_confidence_score int not null default 0 check (dna_confidence_score between 0 and 100),
  profile_version int not null default 1,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (user_id)
);

-- 1.3 uploaded_scripts
create table if not exists public.uploaded_scripts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  source_type text not null,
  file_name text,
  file_type text,
  storage_path text,
  raw_text text,
  processing_status text not null default 'ready',
  script_word_count int,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 1.4 generated_ideas
create table if not exists public.generated_ideas (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  topic_title text not null,
  hook_angle text not null,
  why_fits_dna text,
  recommended_format text not null,
  category text not null,
  strategic_goal text not null,
  strategic_value_score int not null default 0 check (strategic_value_score between 0 and 100),
  is_saved boolean not null default false,
  source_profile_version int,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 1.5 generated_scripts
create table if not exists public.generated_scripts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  idea_id uuid references public.generated_ideas(id) on delete set null,
  format text not null,
  title text,
  hook text,
  body text,
  cta text,
  structure_json jsonb,
  tone_match_score int check (tone_match_score between 0 and 100),
  hook_match_score int check (hook_match_score between 0 and 100),
  strategic_alignment_score int check (strategic_alignment_score between 0 and 100),
  generation_status text not null default 'draft',
  is_published boolean not null default false,
  published_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- ----------------------------------------------------------------------------
-- 2. Performance Feedback & Telemetry
-- ----------------------------------------------------------------------------

-- 2.1 script_performance_snapshots
create table if not exists public.script_performance_snapshots (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  generated_script_id uuid not null references public.generated_scripts(id) on delete cascade,
  snapshot_type text not null,
  creator_goal text not null,
  views int not null default 0,
  retention numeric not null default 0,
  saves int not null default 0,
  comments int not null default 0,
  ctr numeric not null default 0,
  shares int not null default 0,
  reach_score int not null default 0,
  resonance_score int not null default 0,
  raw_payload jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 2.2 script_comparisons
create table if not exists public.script_comparisons (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  idea_id uuid not null references public.generated_ideas(id) on delete cascade,
  status text not null default 'generating',
  first_mode_viewed text,
  last_mode_viewed text,
  recommended_variant_id uuid,
  recommendation_confidence numeric,
  recommendation_reason text,
  selected_variant_id uuid,
  selection_reason text,
  not_selected_reason text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 2.3 comparison_variants
create table if not exists public.comparison_variants (
  id uuid primary key default gen_random_uuid(),
  comparison_id uuid not null references public.script_comparisons(id) on delete cascade,
  generation_mode text not null,
  generated_script_id uuid references public.generated_scripts(id) on delete cascade,
  generation_duration_ms int,
  predicted_reach_score numeric,
  predicted_resonance_score numeric,
  predicted_weighted_score numeric,
  is_baseline_pure boolean default true,
  baseline_purity_log text,
  created_at timestamptz not null default now()
);

alter table public.script_comparisons
  drop constraint if exists fk_recommended_variant,
  add constraint fk_recommended_variant
  foreign key (recommended_variant_id) references public.comparison_variants(id) on delete set null;

alter table public.script_comparisons
  drop constraint if exists fk_selected_variant,
  add constraint fk_selected_variant
  foreign key (selected_variant_id) references public.comparison_variants(id) on delete set null;

-- 2.4 usage_logs
create table if not exists public.usage_logs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  action text not null,
  resource_type text not null,
  resource_id uuid,
  metadata jsonb,
  created_at timestamptz not null default now()
);

-- ----------------------------------------------------------------------------
-- 3. Trend Intelligence & Creator Matching
-- ----------------------------------------------------------------------------

-- 3.1 trend_clusters
create table if not exists public.trend_clusters (
  id uuid primary key default gen_random_uuid(),
  cluster_name text not null,
  niche text not null,
  primary_keyword text not null,
  keywords text[] not null default '{}',
  momentum_score numeric not null default 0.0,
  virality_velocity numeric not null default 0.0,
  lifecycle_stage text not null default 'emerging',
  first_detected_at timestamptz not null default now(),
  peak_predicted_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 3.2 trend_signals
create table if not exists public.trend_signals (
  id uuid primary key default gen_random_uuid(),
  trend_cluster_id uuid not null references public.trend_clusters(id) on delete cascade,
  source_platform text not null,
  signal_type text not null,
  raw_payload jsonb not null default '{}',
  volume_count int not null default 0,
  growth_rate numeric not null default 0.0,
  detected_at timestamptz not null default now()
);

-- 3.3 trend_embeddings
create table if not exists public.trend_embeddings (
  id uuid primary key default gen_random_uuid(),
  trend_cluster_id uuid not null references public.trend_clusters(id) on delete cascade,
  content_chunk text not null,
  embedding vector(1536),
  metadata jsonb not null default '{}',
  created_at timestamptz not null default now()
);

-- 3.4 creator_niche_profiles
create table if not exists public.creator_niche_profiles (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  niche text not null,
  topics text[] not null default '{}',
  target_audience_summary text,
  audience_sophistication text default 'intermediate',
  content_pillars text[] not null default '{}',
  voice_embedding vector(1536),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (user_id, niche)
);

-- 3.5 trend_creator_matches
create table if not exists public.trend_creator_matches (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  trend_cluster_id uuid not null references public.trend_clusters(id) on delete cascade,
  fit_score int not null default 0 check (fit_score between 0 and 100),
  audience_alignment_score int not null default 0 check (audience_alignment_score between 0 and 100),
  content_style_compatibility int not null default 0 check (content_style_compatibility between 0 and 100),
  predicted_virality_lift numeric not null default 1.0,
  recommended_angle text,
  status text not null default 'new',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 3.6 trend_match_feedback
create table if not exists public.trend_match_feedback (
  id uuid primary key default gen_random_uuid(),
  match_id uuid not null references public.trend_creator_matches(id) on delete cascade,
  user_id uuid not null references public.users(id) on delete cascade,
  action text not null,
  feedback_notes text,
  created_at timestamptz not null default now()
);

-- ----------------------------------------------------------------------------
-- 4. Opportunity Expansion Engine
-- ----------------------------------------------------------------------------

-- 4.1 opportunity_clusters
create table if not exists public.opportunity_clusters (
  id uuid primary key default gen_random_uuid(),
  cluster_name text not null,
  niche text not null,
  category text not null default 'unmet_demand',
  growth_potential_score int not null default 0 check (growth_potential_score between 0 and 100),
  market_saturation_level text not null default 'low',
  target_audience_segment text,
  summary text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 4.2 expansion_recommendations
create table if not exists public.expansion_recommendations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  opportunity_cluster_id uuid not null references public.opportunity_clusters(id) on delete cascade,
  recommended_format text not null,
  strategic_angle text not null,
  rationale text not null,
  confidence_score int not null default 0 check (confidence_score between 0 and 100),
  status text not null default 'suggested',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 4.3 opportunity_actions
create table if not exists public.opportunity_actions (
  id uuid primary key default gen_random_uuid(),
  recommendation_id uuid not null references public.expansion_recommendations(id) on delete cascade,
  user_id uuid not null references public.users(id) on delete cascade,
  action_type text not null,
  created_idea_id uuid references public.generated_ideas(id) on delete set null,
  metadata jsonb not null default '{}',
  created_at timestamptz not null default now()
);

-- ----------------------------------------------------------------------------
-- 5. Autonomous Agent Orchestration & Execution
-- ----------------------------------------------------------------------------

-- 5.1 workflow_runs
create table if not exists public.workflow_runs (
  id uuid primary key default gen_random_uuid(),
  creator_id uuid not null references public.users(id) on delete cascade,
  workflow_type text not null,
  status text not null default 'pending',
  goal text not null,
  initial_context jsonb not null default '{}',
  final_output jsonb,
  error_message text,
  started_at timestamptz,
  completed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 5.2 agent_runs
create table if not exists public.agent_runs (
  id uuid primary key default gen_random_uuid(),
  workflow_run_id uuid not null references public.workflow_runs(id) on delete cascade,
  agent_role text not null,
  status text not null default 'pending',
  agent_state jsonb not null default '{}',
  retry_count int not null default 0,
  error_message text,
  started_at timestamptz,
  completed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 5.3 agent_tasks
create table if not exists public.agent_tasks (
  id uuid primary key default gen_random_uuid(),
  agent_run_id uuid not null references public.agent_runs(id) on delete cascade,
  task_type text not null,
  status text not null default 'pending',
  input_data jsonb not null default '{}',
  output_data jsonb,
  assigned_agent text,
  started_at timestamptz,
  completed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 5.4 agent_memory
create table if not exists public.agent_memory (
  id uuid primary key default gen_random_uuid(),
  workflow_run_id uuid references public.workflow_runs(id) on delete cascade,
  agent_role text not null,
  memory_type text not null,
  key text not null,
  content text not null,
  embedding vector(1536),
  importance_score numeric not null default 1.0,
  metadata jsonb not null default '{}',
  created_at timestamptz not null default now()
);

-- 5.5 evaluation_scores
create table if not exists public.evaluation_scores (
  id uuid primary key default gen_random_uuid(),
  workflow_run_id uuid not null references public.workflow_runs(id) on delete cascade,
  evaluator_role text not null,
  target_artifact_type text not null,
  target_artifact_id uuid,
  score numeric not null check (score between 0 and 100),
  metrics jsonb not null default '{}',
  feedback text,
  passed boolean not null default false,
  created_at timestamptz not null default now()
);

-- 5.6 tool_executions
create table if not exists public.tool_executions (
  id uuid primary key default gen_random_uuid(),
  agent_run_id uuid not null references public.agent_runs(id) on delete cascade,
  tool_name text not null,
  status text not null default 'running',
  input_params jsonb not null default '{}',
  output_result jsonb,
  execution_time_ms int,
  error_message text,
  created_at timestamptz not null default now()
);

-- 5.7 retry_events
create table if not exists public.retry_events (
  id uuid primary key default gen_random_uuid(),
  agent_run_id uuid not null references public.agent_runs(id) on delete cascade,
  reason text not null,
  previous_state jsonb not null default '{}',
  retry_count int not null,
  strategy text not null default 'exponential_backoff',
  created_at timestamptz not null default now()
);

-- 5.8 execution_traces
create table if not exists public.execution_traces (
  id uuid primary key default gen_random_uuid(),
  workflow_run_id uuid not null references public.workflow_runs(id) on delete cascade,
  agent_role text,
  event_type text not null,
  message text not null,
  payload jsonb not null default '{}',
  created_at timestamptz not null default now()
);

-- ----------------------------------------------------------------------------
-- 6. Sprint 9 Workspace Collaboration
-- ----------------------------------------------------------------------------

-- 6.1 workspace_memberships
create table if not exists public.workspace_memberships (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  user_id uuid not null references public.users(id) on delete cascade,
  role text not null default 'member',
  joined_at timestamptz not null default now(),
  unique (workspace_id, user_id)
);

-- 6.2 collaborative_edits
create table if not exists public.collaborative_edits (
  id uuid primary key default gen_random_uuid(),
  document_type text not null,
  document_id uuid not null,
  editor_user_id uuid not null references public.users(id) on delete cascade,
  change_delta jsonb not null,
  version_number int not null default 1,
  created_at timestamptz not null default now()
);

-- 6.3 comment_threads
create table if not exists public.comment_threads (
  id uuid primary key default gen_random_uuid(),
  document_type text not null,
  document_id uuid not null,
  author_user_id uuid not null references public.users(id) on delete cascade,
  content text not null,
  resolved boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 6.4 asset_versions
create table if not exists public.asset_versions (
  id uuid primary key default gen_random_uuid(),
  asset_type text not null,
  asset_id uuid not null,
  version_number int not null,
  creator_user_id uuid not null references public.users(id) on delete cascade,
  storage_path text,
  content_payload jsonb,
  commit_message text,
  created_at timestamptz not null default now()
);

-- 6.5 audit_logs
create table if not exists public.audit_logs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references public.users(id) on delete set null,
  action text not null,
  resource_type text not null,
  resource_id uuid,
  details jsonb not null default '{}',
  created_at timestamptz not null default now()
);

-- 6.6 team_shared_templates
create table if not exists public.team_shared_templates (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  creator_user_id uuid not null references public.users(id) on delete cascade,
  title text not null,
  template_type text not null,
  content jsonb not null,
  is_public boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- ----------------------------------------------------------------------------
-- 7. Sprint 10 Self-Improving Versioning & Snapshots
-- ----------------------------------------------------------------------------

-- 7.1 workflow_versions
create table if not exists public.workflow_versions (
  id uuid primary key default gen_random_uuid(),
  workflow_run_id uuid not null references public.workflow_runs(id) on delete cascade,
  version_number int not null,
  description text,
  created_by uuid references public.users(id) on delete set null,
  created_at timestamptz not null default now(),
  unique (workflow_run_id, version_number)
);

-- 7.2 workflow_snapshots
create table if not exists public.workflow_snapshots (
  id uuid primary key default gen_random_uuid(),
  version_id uuid not null references public.workflow_versions(id) on delete cascade,
  snapshot_state jsonb not null,
  created_at timestamptz not null default now()
);

-- 7.3 workflow_branches
create table if not exists public.workflow_branches (
  id uuid primary key default gen_random_uuid(),
  parent_workflow_id uuid not null references public.workflow_runs(id) on delete cascade,
  child_workflow_id uuid not null references public.workflow_runs(id) on delete cascade,
  branch_name text not null,
  fork_point_version int not null,
  created_at timestamptz not null default now()
);

-- 7.4 execution_diffs
create table if not exists public.execution_diffs (
  id uuid primary key default gen_random_uuid(),
  workflow_run_id_a uuid not null references public.workflow_runs(id) on delete cascade,
  workflow_run_id_b uuid not null references public.workflow_runs(id) on delete cascade,
  diff_payload jsonb not null,
  created_at timestamptz not null default now()
);

-- 7.5 execution_outcomes
create table if not exists public.execution_outcomes (
  id uuid primary key default gen_random_uuid(),
  workflow_run_id uuid not null references public.workflow_runs(id) on delete cascade,
  metric_name text not null,
  metric_value numeric not null,
  recorded_at timestamptz not null default now()
);

-- 7.6 creator_feedback
create table if not exists public.creator_feedback (
  id uuid primary key default gen_random_uuid(),
  workflow_run_id uuid not null references public.workflow_runs(id) on delete cascade,
  user_id uuid not null references public.users(id) on delete cascade,
  rating int check (rating between 1 and 5),
  comments text,
  created_at timestamptz not null default now()
);

-- ----------------------------------------------------------------------------
-- 8. Sprint 11 Self-Optimizing Reinforcement Learning
-- ----------------------------------------------------------------------------

-- 8.1 strategy_templates
create table if not exists public.strategy_templates (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  domain text not null,
  config_json jsonb not null default '{}',
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 8.2 strategy_mutations
create table if not exists public.strategy_mutations (
  id uuid primary key default gen_random_uuid(),
  parent_strategy_id uuid not null references public.strategy_templates(id) on delete cascade,
  mutation_delta jsonb not null,
  performance_score numeric default 0.0,
  quarantine_status text not null default 'active',
  created_at timestamptz not null default now()
);

-- 8.3 routing_policies
create table if not exists public.routing_policies (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  policy_type text not null default 'thompson_sampling',
  parameters jsonb not null default '{}',
  created_at timestamptz not null default now()
);

-- 8.4 arm_allocations
create table if not exists public.arm_allocations (
  id uuid primary key default gen_random_uuid(),
  policy_id uuid not null references public.routing_policies(id) on delete cascade,
  arm_name text not null,
  alpha numeric not null default 1.0,
  beta numeric not null default 1.0,
  updated_at timestamptz not null default now()
);

-- 8.5 policy_evaluations
create table if not exists public.policy_evaluations (
  id uuid primary key default gen_random_uuid(),
  policy_id uuid not null references public.routing_policies(id) on delete cascade,
  selected_arm text not null,
  reward numeric,
  evaluated_at timestamptz not null default now()
);

-- 8.6 reinforcement_rewards
create table if not exists public.reinforcement_rewards (
  id uuid primary key default gen_random_uuid(),
  workflow_run_id uuid not null references public.workflow_runs(id) on delete cascade,
  reward_value numeric not null,
  source text not null,
  created_at timestamptz not null default now()
);

-- ----------------------------------------------------------------------------
-- 9. Sprint 12 External Learning & Distillation
-- ----------------------------------------------------------------------------

-- 9.1 external_benchmarks
create table if not exists public.external_benchmarks (
  id uuid primary key default gen_random_uuid(),
  platform text not null,
  category text not null,
  metric_name text not null,
  benchmark_value numeric not null,
  sample_size int default 1000,
  synced_at timestamptz not null default now()
);

-- 9.2 pattern_clusters
create table if not exists public.pattern_clusters (
  id uuid primary key default gen_random_uuid(),
  cluster_label text not null,
  feature_vector vector(1536),
  description text,
  created_at timestamptz not null default now()
);

-- 9.3 learning_insights
create table if not exists public.learning_insights (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  insight_text text not null,
  confidence_score numeric check (confidence_score between 0 and 1),
  source_cluster_id uuid references public.pattern_clusters(id) on delete set null,
  created_at timestamptz not null default now()
);

-- 9.4 insight_applications
create table if not exists public.insight_applications (
  id uuid primary key default gen_random_uuid(),
  insight_id uuid not null references public.learning_insights(id) on delete cascade,
  applied_to_workflow_id uuid references public.workflow_runs(id) on delete cascade,
  result_outcome text,
  applied_at timestamptz not null default now()
);

-- 9.5 distilled_rules
create table if not exists public.distilled_rules (
  id uuid primary key default gen_random_uuid(),
  rule_code text not null unique,
  rule_condition text not null,
  action_instruction text not null,
  weight numeric default 1.0,
  created_at timestamptz not null default now()
);

-- 9.6 benchmark_sync_logs
create table if not exists public.benchmark_sync_logs (
  id uuid primary key default gen_random_uuid(),
  source text not null,
  records_processed int default 0,
  status text not null,
  log_message text,
  created_at timestamptz not null default now()
);

-- ----------------------------------------------------------------------------
-- 10. Platform Connections (OAuth & Token Storage)
-- ----------------------------------------------------------------------------

-- 10.1 creator_platform_connections
create table if not exists public.creator_platform_connections (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  platform text not null,
  platform_user_id text,
  encrypted_access_token text not null,
  encrypted_refresh_token text,
  token_expires_at timestamptz,
  scopes text[] not null default '{}',
  metadata jsonb not null default '{}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (user_id, platform)
);

-- ----------------------------------------------------------------------------
-- 11. Performance Indexes
-- ----------------------------------------------------------------------------
create index if not exists idx_script_performance_snapshots_user on public.script_performance_snapshots (user_id, created_at desc);
create index if not exists idx_script_performance_snapshots_script on public.script_performance_snapshots (generated_script_id);
create index if not exists idx_script_comparisons_user_created on public.script_comparisons (user_id, created_at desc);
create index if not exists idx_script_comparisons_recommended_variant_id on public.script_comparisons (recommended_variant_id);
create index if not exists idx_script_comparisons_selected_variant_id on public.script_comparisons (selected_variant_id);
create index if not exists idx_comparison_variants_comparison_id on public.comparison_variants (comparison_id);
create index if not exists idx_comparison_variants_generated_script_id on public.comparison_variants (generated_script_id);
create index if not exists idx_usage_logs_user_created on public.usage_logs (user_id, created_at desc);
create index if not exists idx_trend_clusters_momentum on public.trend_clusters (momentum_score desc);
create index if not exists idx_trend_signals_cluster on public.trend_signals (trend_cluster_id);
create index if not exists idx_trend_creator_matches_user on public.trend_creator_matches (user_id, fit_score desc);
create index if not exists idx_workflow_runs_creator on public.workflow_runs (creator_id, status);
create index if not exists idx_agent_runs_workflow on public.agent_runs (workflow_run_id);
create index if not exists idx_agent_tasks_agent_run on public.agent_tasks (agent_run_id);
create index if not exists idx_agent_memory_workflow on public.agent_memory (workflow_run_id, agent_role);
create index if not exists idx_creator_platform_connections_user on public.creator_platform_connections (user_id, platform);

-- ----------------------------------------------------------------------------
-- 12. Triggers for Automatic updated_at Timestamps
-- ----------------------------------------------------------------------------
drop trigger if exists trg_users_updated_at on public.users;
create trigger trg_users_updated_at before update on public.users for each row execute function public.set_updated_at();

drop trigger if exists trg_creator_profiles_updated_at on public.creator_profiles;
create trigger trg_creator_profiles_updated_at before update on public.creator_profiles for each row execute function public.set_updated_at();

drop trigger if exists trg_uploaded_scripts_updated_at on public.uploaded_scripts;
create trigger trg_uploaded_scripts_updated_at before update on public.uploaded_scripts for each row execute function public.set_updated_at();

drop trigger if exists trg_generated_ideas_updated_at on public.generated_ideas;
create trigger trg_generated_ideas_updated_at before update on public.generated_ideas for each row execute function public.set_updated_at();

drop trigger if exists trg_generated_scripts_updated_at on public.generated_scripts;
create trigger trg_generated_scripts_updated_at before update on public.generated_scripts for each row execute function public.set_updated_at();

drop trigger if exists trg_script_performance_snapshots_updated_at on public.script_performance_snapshots;
create trigger trg_script_performance_snapshots_updated_at before update on public.script_performance_snapshots for each row execute function public.set_updated_at();

drop trigger if exists trg_script_comparisons_updated_at on public.script_comparisons;
create trigger trg_script_comparisons_updated_at before update on public.script_comparisons for each row execute function public.set_updated_at();

drop trigger if exists trg_trend_clusters_updated_at on public.trend_clusters;
create trigger trg_trend_clusters_updated_at before update on public.trend_clusters for each row execute function public.set_updated_at();

drop trigger if exists trg_creator_niche_profiles_updated_at on public.creator_niche_profiles;
create trigger trg_creator_niche_profiles_updated_at before update on public.creator_niche_profiles for each row execute function public.set_updated_at();

drop trigger if exists trg_trend_creator_matches_updated_at on public.trend_creator_matches;
create trigger trg_trend_creator_matches_updated_at before update on public.trend_creator_matches for each row execute function public.set_updated_at();

drop trigger if exists trg_opportunity_clusters_updated_at on public.opportunity_clusters;
create trigger trg_opportunity_clusters_updated_at before update on public.opportunity_clusters for each row execute function public.set_updated_at();

drop trigger if exists trg_expansion_recommendations_updated_at on public.expansion_recommendations;
create trigger trg_expansion_recommendations_updated_at before update on public.expansion_recommendations for each row execute function public.set_updated_at();

drop trigger if exists trg_workflow_runs_updated_at on public.workflow_runs;
create trigger trg_workflow_runs_updated_at before update on public.workflow_runs for each row execute function public.set_updated_at();

drop trigger if exists trg_agent_runs_updated_at on public.agent_runs;
create trigger trg_agent_runs_updated_at before update on public.agent_runs for each row execute function public.set_updated_at();

drop trigger if exists trg_agent_tasks_updated_at on public.agent_tasks;
create trigger trg_agent_tasks_updated_at before update on public.agent_tasks for each row execute function public.set_updated_at();

drop trigger if exists trg_team_shared_templates_updated_at on public.team_shared_templates;
create trigger trg_team_shared_templates_updated_at before update on public.team_shared_templates for each row execute function public.set_updated_at();

drop trigger if exists trg_strategy_templates_updated_at on public.strategy_templates;
create trigger trg_strategy_templates_updated_at before update on public.strategy_templates for each row execute function public.set_updated_at();

drop trigger if exists trg_creator_platform_connections_updated_at on public.creator_platform_connections;
create trigger trg_creator_platform_connections_updated_at before update on public.creator_platform_connections for each row execute function public.set_updated_at();

-- ----------------------------------------------------------------------------
-- 13. Row Level Security (RLS) Policies (Subquery Initplan Optimized)
-- ----------------------------------------------------------------------------
alter table public.users enable row level security;
alter table public.creator_profiles enable row level security;
alter table public.uploaded_scripts enable row level security;
alter table public.generated_ideas enable row level security;
alter table public.generated_scripts enable row level security;
alter table public.script_performance_snapshots enable row level security;
alter table public.script_comparisons enable row level security;
alter table public.comparison_variants enable row level security;
alter table public.usage_logs enable row level security;
alter table public.creator_niche_profiles enable row level security;
alter table public.trend_creator_matches enable row level security;
alter table public.expansion_recommendations enable row level security;
alter table public.workflow_runs enable row level security;
alter table public.creator_platform_connections enable row level security;

drop policy if exists users_owner_access on public.users;
create policy users_owner_access on public.users for all using ((select auth.uid()) = id) with check ((select auth.uid()) = id);

drop policy if exists creator_profiles_owner_access on public.creator_profiles;
create policy creator_profiles_owner_access on public.creator_profiles for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

drop policy if exists uploaded_scripts_owner_access on public.uploaded_scripts;
create policy uploaded_scripts_owner_access on public.uploaded_scripts for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

drop policy if exists generated_ideas_owner_access on public.generated_ideas;
create policy generated_ideas_owner_access on public.generated_ideas for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

drop policy if exists generated_scripts_owner_access on public.generated_scripts;
create policy generated_scripts_owner_access on public.generated_scripts for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

drop policy if exists script_performance_snapshots_owner_access on public.script_performance_snapshots;
create policy script_performance_snapshots_owner_access on public.script_performance_snapshots for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

drop policy if exists script_comparisons_owner_access on public.script_comparisons;
create policy script_comparisons_owner_access on public.script_comparisons for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

drop policy if exists comparison_variants_owner_access on public.comparison_variants;
create policy comparison_variants_owner_access on public.comparison_variants for all using (comparison_id in (select id from public.script_comparisons where user_id = (select auth.uid())));

drop policy if exists usage_logs_owner_access on public.usage_logs;
create policy usage_logs_owner_access on public.usage_logs for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

drop policy if exists creator_niche_profiles_owner_access on public.creator_niche_profiles;
create policy creator_niche_profiles_owner_access on public.creator_niche_profiles for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

drop policy if exists trend_creator_matches_owner_access on public.trend_creator_matches;
create policy trend_creator_matches_owner_access on public.trend_creator_matches for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

drop policy if exists expansion_recommendations_owner_access on public.expansion_recommendations;
create policy expansion_recommendations_owner_access on public.expansion_recommendations for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

drop policy if exists workflow_runs_owner_access on public.workflow_runs;
create policy workflow_runs_owner_access on public.workflow_runs for all using ((select auth.uid()) = creator_id) with check ((select auth.uid()) = creator_id);

drop policy if exists "Users can manage own platform connections" on public.creator_platform_connections;
create policy "Users can manage own platform connections" on public.creator_platform_connections for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

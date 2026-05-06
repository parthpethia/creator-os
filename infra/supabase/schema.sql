-- CreatorOS MVP schema (Supabase Postgres)
-- Lean, startup-ready, and aligned to product flow.

-- Required for gen_random_uuid()
create extension if not exists pgcrypto;

-- Optional: helpful for text search and future embeddings.
create extension if not exists pg_trgm;

-- 1) users
-- Mirrors app-level profile fields while auth identity lives in auth.users.
create table if not exists public.users (
  id uuid primary key references auth.users(id) on delete cascade,
  email text not null unique,
  display_name text,
  primary_platform text,
  primary_niche text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 2) creator_profiles
-- Stores strategic voice metadata derived from uploads + user input.
create table if not exists public.creator_profiles (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  content_style text not null default 'mixed', -- short-form | long-form | mixed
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

-- 3) uploaded_scripts
-- Stores script assets and normalized text used for DNA analysis.
create table if not exists public.uploaded_scripts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  source_type text not null, -- file | paste
  file_name text,
  file_type text, -- txt | docx | pdf (or null for pasted)
  storage_path text, -- path in Supabase Storage when applicable
  raw_text text,
  processing_status text not null default 'ready', -- queued | processing | ready | failed
  script_word_count int,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 4) generated_ideas
-- Personalized opportunities produced from Creator DNA profile.
create table if not exists public.generated_ideas (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  topic_title text not null,
  hook_angle text not null,
  why_fits_dna text,
  recommended_format text not null, -- short-form | long-form | carousel | thread
  category text not null, -- viral | evergreen | authority | community
  strategic_goal text not null, -- growth | authority | engagement
  strategic_value_score int not null default 0 check (strategic_value_score between 0 and 100),
  is_saved boolean not null default false,
  source_profile_version int,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 5) generated_scripts
-- Draft scripts generated from chosen ideas and creator profile signals.
create table if not exists public.generated_scripts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  idea_id uuid references public.generated_ideas(id) on delete set null,
  format text not null, -- short-form | long-form | carousel | thread
  title text,
  hook text,
  body text,
  cta text,
  structure_json jsonb, -- slide-by-slide or thread structure
  tone_match_score int check (tone_match_score between 0 and 100),
  hook_match_score int check (hook_match_score between 0 and 100),
  strategic_alignment_score int check (strategic_alignment_score between 0 and 100),
  generation_status text not null default 'draft', -- draft | saved | exported
  is_published boolean not null default false,
  published_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Indexes for common queries in dashboard flow.
create index if not exists idx_uploaded_scripts_user_created
  on public.uploaded_scripts (user_id, created_at desc);

create index if not exists idx_generated_ideas_user_created
  on public.generated_ideas (user_id, created_at desc);

create index if not exists idx_generated_scripts_user_created
  on public.generated_scripts (user_id, created_at desc);

create index if not exists idx_generated_scripts_idea_id
  on public.generated_scripts (idea_id);

-- 6) script_performance_snapshots
-- Captures post-publication performance data to drive CreatorOS intelligence.
create table if not exists public.script_performance_snapshots (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  generated_script_id uuid not null references public.generated_scripts(id) on delete cascade,
  snapshot_type text not null, -- day1 | day7 | day30 | custom
  creator_goal text not null, -- growth | authority | conversion | community
  views int not null default 0,
  retention numeric not null default 0, -- percentage
  saves int not null default 0,
  comments int not null default 0,
  ctr numeric not null default 0, -- percentage
  shares int not null default 0,
  reach_score int not null default 0,
  resonance_score int not null default 0,
  raw_payload jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_script_performance_snapshots_user
  on public.script_performance_snapshots (user_id, created_at desc);

create index if not exists idx_script_performance_snapshots_script
  on public.script_performance_snapshots (generated_script_id);

-- Generic updated_at trigger helper.
create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists trg_users_updated_at on public.users;
create trigger trg_users_updated_at
before update on public.users
for each row execute function public.set_updated_at();

drop trigger if exists trg_creator_profiles_updated_at on public.creator_profiles;
create trigger trg_creator_profiles_updated_at
before update on public.creator_profiles
for each row execute function public.set_updated_at();

drop trigger if exists trg_uploaded_scripts_updated_at on public.uploaded_scripts;
create trigger trg_uploaded_scripts_updated_at
before update on public.uploaded_scripts
for each row execute function public.set_updated_at();

drop trigger if exists trg_generated_ideas_updated_at on public.generated_ideas;
create trigger trg_generated_ideas_updated_at
before update on public.generated_ideas
for each row execute function public.set_updated_at();

drop trigger if exists trg_generated_scripts_updated_at on public.generated_scripts;
create trigger trg_generated_scripts_updated_at
before update on public.generated_scripts
for each row execute function public.set_updated_at();

drop trigger if exists trg_script_performance_snapshots_updated_at on public.script_performance_snapshots;
create trigger trg_script_performance_snapshots_updated_at
before update on public.script_performance_snapshots
for each row execute function public.set_updated_at();

-- Row Level Security: user-is-owner model for MVP.
alter table public.users enable row level security;
alter table public.creator_profiles enable row level security;
alter table public.uploaded_scripts enable row level security;
alter table public.generated_ideas enable row level security;
alter table public.generated_scripts enable row level security;
alter table public.script_performance_snapshots enable row level security;

drop policy if exists users_owner_access on public.users;
create policy users_owner_access on public.users
for all
using (auth.uid() = id)
with check (auth.uid() = id);

drop policy if exists creator_profiles_owner_access on public.creator_profiles;
create policy creator_profiles_owner_access on public.creator_profiles
for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists uploaded_scripts_owner_access on public.uploaded_scripts;
create policy uploaded_scripts_owner_access on public.uploaded_scripts
for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists generated_ideas_owner_access on public.generated_ideas;
create policy generated_ideas_owner_access on public.generated_ideas
for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists generated_scripts_owner_access on public.generated_scripts;
create policy generated_scripts_owner_access on public.generated_scripts
for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists script_performance_snapshots_owner_access on public.script_performance_snapshots;
create policy script_performance_snapshots_owner_access on public.script_performance_snapshots
for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

-- 7) script_comparisons
-- Tracks a synchronous 4-mode comparative generation session.
create table if not exists public.script_comparisons (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  idea_id uuid not null references public.generated_ideas(id) on delete cascade,
  status text not null default 'generating', -- generating | completed | abandoned
  first_mode_viewed text,
  last_mode_viewed text,
  recommended_variant_id uuid, -- Reference to comparison_variants (added via alter table)
  recommendation_confidence numeric,
  recommendation_reason text,
  selected_variant_id uuid,
  selection_reason text,
  not_selected_reason text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 8) comparison_variants
-- Stores the 4 individual variants generated during a comparison session.
create table if not exists public.comparison_variants (
  id uuid primary key default gen_random_uuid(),
  comparison_id uuid not null references public.script_comparisons(id) on delete cascade,
  generation_mode text not null, -- baseline | voice_only | voice_audience | performance_optimized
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
  add constraint fk_recommended_variant
  foreign key (recommended_variant_id) references public.comparison_variants(id) on delete set null;

alter table public.script_comparisons
  add constraint fk_selected_variant
  foreign key (selected_variant_id) references public.comparison_variants(id) on delete set null;

-- Indexes for performance
create index if not exists idx_script_comparisons_user_created
  on public.script_comparisons (user_id, created_at desc);

create index if not exists idx_comparison_variants_comparison_id
  on public.comparison_variants (comparison_id);

-- updated_at trigger for script_comparisons
drop trigger if exists trg_script_comparisons_updated_at on public.script_comparisons;
create trigger trg_script_comparisons_updated_at
before update on public.script_comparisons
for each row execute function public.set_updated_at();

-- RLS policies
alter table public.script_comparisons enable row level security;
alter table public.comparison_variants enable row level security;

drop policy if exists script_comparisons_owner_access on public.script_comparisons;
create policy script_comparisons_owner_access on public.script_comparisons
for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

drop policy if exists comparison_variants_owner_access on public.comparison_variants;
create policy comparison_variants_owner_access on public.comparison_variants
for all
using (
  comparison_id in (
    select id from public.script_comparisons where user_id = auth.uid()
  )
)
with check (
  comparison_id in (
    select id from public.script_comparisons where user_id = auth.uid()
  )
);

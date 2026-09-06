-- ============================================================================
-- Migration 00020: Production-Ready State, Content Sources, DNA Versions, Script Versions
-- ============================================================================

-- 1. workspace_state (Canonical Server State to eliminate fragile localStorage)
create table if not exists public.workspace_state (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  onboarding_status text not null default 'not_started', -- not_started|profile_created|content_uploaded|dna_generated|completed
  profile_complete boolean not null default false,
  platform_connected boolean not null default false,
  corpus_ready boolean not null default false,
  dna_status text not null default 'pending', -- pending|ready|failed
  dna_version int not null default 0,
  first_ideas_generated boolean not null default false,
  first_script_created boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (user_id)
);

-- 2. content_sources (Multi-format & URL Ingestion with SHA-256 Deduplication)
create table if not exists public.content_sources (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  source_type text not null, -- txt|pdf|docx|youtube_video|youtube_channel|manual_script
  source_url text,
  title text not null,
  raw_content text,
  content_hash text not null,
  status text not null default 'pending', -- pending|processing|ready|failed
  error text,
  created_at timestamptz not null default now(),
  processed_at timestamptz,
  unique (user_id, content_hash)
);

-- 3. creator_dna_versions (Auditable, versioned DNA with custom rules)
create table if not exists public.creator_dna_versions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  version int not null default 1,
  tone text not null,
  voice text,
  content_pillars jsonb not null default '[]'::jsonb,
  hook_patterns jsonb not null default '[]'::jsonb,
  pacing text,
  cta_patterns jsonb not null default '[]'::jsonb,
  audience text,
  brand_rules jsonb not null default '[]'::jsonb,
  avoid_words jsonb not null default '[]'::jsonb,
  preferred_words jsonb not null default '[]'::jsonb,
  confidence int not null default 85 check (confidence between 0 and 100),
  source_count int not null default 0,
  created_at timestamptz not null default now()
);

-- 4. script_versions (Immutable version history: Compare, Restore, Duplicate)
create table if not exists public.script_versions (
  id uuid primary key default gen_random_uuid(),
  script_id uuid not null references public.generated_scripts(id) on delete cascade,
  user_id uuid not null references public.users(id) on delete cascade,
  version_number int not null default 1,
  title text,
  hook text,
  body text,
  cta text,
  structure_json jsonb,
  change_summary text,
  created_at timestamptz not null default now()
);

-- Triggers for updated_at
drop trigger if exists trg_workspace_state_updated_at on public.workspace_state;
create trigger trg_workspace_state_updated_at before update on public.workspace_state for each row execute function public.set_updated_at();

-- Enable RLS on all new tables
alter table public.workspace_state enable row level security;
alter table public.content_sources enable row level security;
alter table public.creator_dna_versions enable row level security;
alter table public.script_versions enable row level security;

-- Tenant Isolation Policies
drop policy if exists workspace_state_owner_access on public.workspace_state;
create policy workspace_state_owner_access on public.workspace_state
  for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

drop policy if exists content_sources_owner_access on public.content_sources;
create policy content_sources_owner_access on public.content_sources
  for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

drop policy if exists creator_dna_versions_owner_access on public.creator_dna_versions;
create policy creator_dna_versions_owner_access on public.creator_dna_versions
  for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

drop policy if exists script_versions_owner_access on public.script_versions;
create policy script_versions_owner_access on public.script_versions
  for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

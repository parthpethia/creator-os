-- ============================================================================
-- Migration 00023: Unified Ingestion, Content Understanding, Format/POV, DNA v3
-- ============================================================================

-- 1. Ensure Voice & Audience tables exist cleanly in canonical schema
create table if not exists public.brand_voices (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  name text not null default 'Primary Voice',
  tone_map jsonb not null default '{}'::jsonb,
  vocabulary text[] not null default '{}',
  sentence_style jsonb not null default '{}'::jsonb,
  sample_count int not null default 0,
  is_default boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.creator_voice_embeddings (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  voice_id uuid not null references public.brand_voices(id) on delete cascade,
  content_id uuid,
  source_type text not null default 'upload',
  chunk_type text not null,
  text_chunk text not null,
  embedding vector(1536),
  token_count int not null default 0,
  content_format text,
  language text,
  embedding_status text not null default 'unavailable',
  embedding_model text,
  processing_version text,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

alter table public.creator_voice_embeddings
  alter column embedding drop not null;

alter table public.creator_voice_embeddings
  add column if not exists content_id uuid,
  add column if not exists content_format text,
  add column if not exists language text,
  add column if not exists embedding_status text not null default 'unavailable',
  add column if not exists embedding_model text,
  add column if not exists processing_version text;

create table if not exists public.audience_personas (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  name text not null default 'Primary Audience',
  psychographics jsonb not null default '{}'::jsonb,
  pain_points text[] not null default '{}',
  goals text[] not null default '{}',
  content_prefs jsonb not null default '{}'::jsonb,
  platforms text[] not null default '{}',
  is_default boolean not null default true,
  is_hypothesis boolean not null default true,
  creator_overrides jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table public.audience_personas
  add column if not exists is_hypothesis boolean not null default true,
  add column if not exists creator_overrides jsonb not null default '{}'::jsonb;

-- 2. Enhance content_sources as the canonical ingestion/source registry
alter table public.content_sources
  add column if not exists original_filename text,
  add column if not exists external_source_id text,
  add column if not exists canonical_url text,
  add column if not exists url_format text,
  add column if not exists extraction_status text not null default 'completed',
  add column if not exists processing_status text not null default 'pending',
  add column if not exists retry_count int not null default 0,
  add column if not exists last_error text,
  add column if not exists retryable boolean not null default true,
  add column if not exists content_id uuid,
  add column if not exists metadata_json jsonb not null default '{}'::jsonb;

-- 3. Enhance uploaded_scripts as the canonical analyzable content record
alter table public.uploaded_scripts
  add column if not exists source_id uuid,
  add column if not exists content_hash text,
  add column if not exists normalized_text text,
  add column if not exists title text,
  add column if not exists language text,
  add column if not exists content_format text not null default 'unknown',
  add column if not exists content_type text not null default 'unknown',
  add column if not exists pov_type text not null default 'unknown',
  add column if not exists duration_seconds int,
  add column if not exists transcript_segments jsonb,
  add column if not exists understanding_json jsonb not null default '{}'::jsonb,
  add column if not exists processing_version text,
  add column if not exists metadata_json jsonb not null default '{}'::jsonb;

-- 4. Enhance creator_profiles & creator_dna_versions with structured DNA, fingerprint & provenance
alter table public.creator_profiles
  add column if not exists dna_json jsonb not null default '{}'::jsonb,
  add column if not exists input_fingerprint text,
  add column if not exists analysis_version text,
  add column if not exists preferred_content_style text;

alter table public.creator_dna_versions
  add column if not exists dna_json jsonb not null default '{}'::jsonb,
  add column if not exists input_fingerprint text,
  add column if not exists analysis_version text,
  add column if not exists provenance_json jsonb not null default '{}'::jsonb;

-- 5. Enhance workspace_state with processing timestamps, errors & user format preference
alter table public.workspace_state
  add column if not exists last_processed_at timestamptz,
  add column if not exists last_error text,
  add column if not exists preferred_content_style text not null default 'mixed';

-- 6. Enhance generated_scripts with explicit POV instruction (separate from format)
alter table public.generated_scripts
  add column if not exists pov_instruction text;

-- 7. Deduplication & Performance Indexes
create unique index if not exists uq_uploaded_scripts_user_hash
  on public.uploaded_scripts (user_id, content_hash)
  where content_hash is not null;

create index if not exists idx_uploaded_scripts_user_created
  on public.uploaded_scripts (user_id, created_at desc);

create index if not exists idx_uploaded_scripts_user_format
  on public.uploaded_scripts (user_id, content_format, pov_type);

create index if not exists idx_uploaded_scripts_user_status
  on public.uploaded_scripts (user_id, processing_status);

create index if not exists idx_content_sources_user_created
  on public.content_sources (user_id, created_at desc);

create index if not exists idx_content_sources_user_status
  on public.content_sources (user_id, processing_status, extraction_status);

create index if not exists idx_content_sources_user_ext_id
  on public.content_sources (user_id, external_source_id)
  where external_source_id is not null;

create index if not exists idx_voice_embeddings_user_content
  on public.creator_voice_embeddings (user_id, content_id);

create index if not exists idx_voice_embeddings_user_chunk_type
  on public.creator_voice_embeddings (user_id, chunk_type);

-- 8. RLS on brand_voices, creator_voice_embeddings, audience_personas
alter table public.brand_voices enable row level security;
alter table public.creator_voice_embeddings enable row level security;
alter table public.audience_personas enable row level security;

drop policy if exists brand_voices_owner_access on public.brand_voices;
create policy brand_voices_owner_access on public.brand_voices
  for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

drop policy if exists creator_voice_embeddings_owner_access on public.creator_voice_embeddings;
create policy creator_voice_embeddings_owner_access on public.creator_voice_embeddings
  for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

drop policy if exists audience_personas_owner_access on public.audience_personas;
create policy audience_personas_owner_access on public.audience_personas
  for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

-- 9. Updated_at triggers for new tables
drop trigger if exists trg_brand_voices_updated_at on public.brand_voices;
create trigger trg_brand_voices_updated_at before update on public.brand_voices
  for each row execute function public.set_updated_at();

drop trigger if exists trg_audience_personas_updated_at on public.audience_personas;
create trigger trg_audience_personas_updated_at before update on public.audience_personas
  for each row execute function public.set_updated_at();

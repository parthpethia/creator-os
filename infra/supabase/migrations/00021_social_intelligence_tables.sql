-- ============================================================================
-- Migration 00021: Social Intelligence Platform Tables
-- Phase 2: Social accounts, content, performance snapshots, and AI insights
-- ============================================================================

-- 1. social_accounts — Normalized social platform connections with rich profile data
create table if not exists public.social_accounts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  platform text not null,                        -- youtube|instagram|tiktok|x|linkedin
  platform_account_id text not null,             -- Platform-native account/channel ID
  username text,
  display_name text,
  profile_picture_url text,
  subscriber_count int,
  bio text,
  account_url text,
  access_status text not null default 'active',  -- active|expired|reauth_required|disconnected
  token_encrypted text,                          -- Fernet-encrypted access token
  refresh_token_encrypted text,                  -- Fernet-encrypted refresh token
  token_expires_at timestamptz,
  scopes text[] not null default '{}',
  last_synced_at timestamptz,
  sync_cursor_json jsonb,                        -- Platform-specific pagination cursor
  metadata_json jsonb not null default '{}',     -- Additional platform-specific data
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (user_id, platform)
);

-- 2. social_content — Platform-neutral imported content records
create table if not exists public.social_content (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  social_account_id uuid not null references public.social_accounts(id) on delete cascade,
  platform text not null,
  platform_content_id text not null,             -- Platform-native content ID (video ID, media ID)
  content_type text not null,                    -- video|short|reel|story|carousel|post|image|live
  title text,
  caption text,
  description text,
  url text,
  thumbnail_url text,
  published_at timestamptz,
  duration_seconds int,
  tags text[] not null default '{}',
  metadata_json jsonb not null default '{}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (social_account_id, platform_content_id)
);

-- 3. content_performance_snapshots — Time-series performance metrics
-- Uses NULL to distinguish "not available" from zero.
create table if not exists public.content_performance_snapshots (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  social_content_id uuid not null references public.social_content(id) on delete cascade,
  platform text not null,
  snapshot_type text not null default 'sync',     -- sync|manual|scheduled
  snapshot_at timestamptz not null default now(),

  -- Core engagement metrics (NULL = not available, 0 = zero)
  views int,
  likes int,
  comments int,
  shares int,
  saves int,

  -- Watch metrics (video-centric)
  watch_time_seconds numeric,
  avg_view_duration_seconds numeric,
  avg_view_percentage numeric,

  -- Discovery metrics
  reach int,
  impressions int,
  click_through_rate numeric,

  -- Follower impact
  followers_gained int,
  followers_lost int,

  -- Computed engagement rate: (likes + comments + shares + saves) / views
  engagement_rate numeric,

  -- Performance scoring (transparent, versioned)
  performance_score numeric,
  score_version text not null default 'v1',
  score_components_json jsonb,

  -- Raw platform response (stripped of tokens/PII)
  raw_metrics_json jsonb,

  created_at timestamptz not null default now()
);

-- 4. creator_performance_insights — AI-generated insights with evidence lineage
create table if not exists public.creator_performance_insights (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  insight_type text not null,                     -- pattern|recommendation|anomaly|dna_proposal
  title text not null,
  observation text,
  evidence text,
  interpretation text,
  recommendation text,
  confidence numeric check (confidence between 0 and 1),
  evidence_content_ids uuid[] not null default '{}',  -- References to social_content IDs
  evidence_snapshot_ids uuid[] not null default '{}',  -- References to content_performance_snapshots IDs
  status text not null default 'pending',         -- pending|applied|dismissed
  applied_at timestamptz,
  created_at timestamptz not null default now()
);

-- ============================================================================
-- Indexes — Optimized for common query patterns
-- ============================================================================
create index if not exists idx_social_accounts_user_platform
  on public.social_accounts (user_id, platform);

create index if not exists idx_social_accounts_status
  on public.social_accounts (access_status)
  where access_status = 'active';

create index if not exists idx_social_content_user_published
  on public.social_content (user_id, published_at desc);

create index if not exists idx_social_content_account_published
  on public.social_content (social_account_id, published_at desc);

create index if not exists idx_social_content_platform_id
  on public.social_content (social_account_id, platform_content_id);

create index if not exists idx_content_perf_snapshots_content
  on public.content_performance_snapshots (social_content_id, snapshot_at desc);

create index if not exists idx_content_perf_snapshots_user_platform
  on public.content_performance_snapshots (user_id, platform, snapshot_at desc);

create index if not exists idx_content_perf_snapshots_user_views
  on public.content_performance_snapshots (user_id, views desc nulls last);

create index if not exists idx_creator_perf_insights_user
  on public.creator_performance_insights (user_id, created_at desc);

create index if not exists idx_creator_perf_insights_status
  on public.creator_performance_insights (user_id, status)
  where status = 'pending';

-- ============================================================================
-- Triggers for updated_at
-- ============================================================================
drop trigger if exists trg_social_accounts_updated_at on public.social_accounts;
create trigger trg_social_accounts_updated_at
  before update on public.social_accounts
  for each row execute function public.set_updated_at();

drop trigger if exists trg_social_content_updated_at on public.social_content;
create trigger trg_social_content_updated_at
  before update on public.social_content
  for each row execute function public.set_updated_at();

-- content_performance_snapshots is append-only (no updated_at needed)
-- creator_performance_insights uses applied_at for state transitions

-- ============================================================================
-- Row Level Security — Strict user isolation
-- ============================================================================
alter table public.social_accounts enable row level security;
alter table public.social_content enable row level security;
alter table public.content_performance_snapshots enable row level security;
alter table public.creator_performance_insights enable row level security;

-- social_accounts: Users can only access their own platform connections
drop policy if exists social_accounts_owner_access on public.social_accounts;
create policy social_accounts_owner_access on public.social_accounts
  for all using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- social_content: Users can only access their own imported content
drop policy if exists social_content_owner_access on public.social_content;
create policy social_content_owner_access on public.social_content
  for all using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- content_performance_snapshots: Users can only access their own metrics
drop policy if exists content_perf_snapshots_owner_access on public.content_performance_snapshots;
create policy content_perf_snapshots_owner_access on public.content_performance_snapshots
  for all using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- creator_performance_insights: Users can only access their own AI insights
drop policy if exists creator_perf_insights_owner_access on public.creator_performance_insights;
create policy creator_perf_insights_owner_access on public.creator_performance_insights
  for all using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

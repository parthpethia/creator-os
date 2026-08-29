-- 00019_platform_connections.sql
-- Migration: Platform Connections & Token Storage for Analytics Ingestion (YouTube / TikTok)

create table if not exists public.creator_platform_connections (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.users(id) on delete cascade,
    platform text not null, -- youtube | tiktok | instagram
    platform_user_id text, -- channel_id or account_id
    encrypted_access_token text not null,
    encrypted_refresh_token text,
    token_expires_at timestamptz,
    scopes text[] not null default '{}',
    metadata jsonb not null default '{}',
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (user_id, platform)
);

-- Index for efficient user connection lookups
create index if not exists idx_creator_platform_connections_user
    on public.creator_platform_connections (user_id, platform);

-- Trigger to update updated_at
drop trigger if exists trg_creator_platform_connections_updated_at on public.creator_platform_connections;
create trigger trg_creator_platform_connections_updated_at
    before update on public.creator_platform_connections
    for each row execute function public.set_updated_at();

-- Row Level Security (RLS)
alter table public.creator_platform_connections enable row level security;

drop policy if exists "Users can manage own platform connections" on public.creator_platform_connections;
create policy "Users can manage own platform connections"
    on public.creator_platform_connections
    for all using (auth.uid() = user_id)
    with check (auth.uid() = user_id);

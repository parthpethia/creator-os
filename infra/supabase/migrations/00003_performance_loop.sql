-- 00003_performance_loop.sql
-- Sprint 6: Adds Performance Feedback Loop infrastructure

-- 1) Update generated_scripts to support publishing status
alter table public.generated_scripts
  add column if not exists is_published boolean not null default false,
  add column if not exists published_at timestamptz;

-- 2) Create script_performance_snapshots table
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

-- Index for efficient aggregations by user
create index if not exists idx_script_performance_snapshots_user
  on public.script_performance_snapshots (user_id, created_at desc);

create index if not exists idx_script_performance_snapshots_script
  on public.script_performance_snapshots (generated_script_id);

-- Updated at trigger
drop trigger if exists trg_script_performance_snapshots_updated_at on public.script_performance_snapshots;
create trigger trg_script_performance_snapshots_updated_at
before update on public.script_performance_snapshots
for each row execute function public.set_updated_at();

-- RLS
alter table public.script_performance_snapshots enable row level security;

drop policy if exists script_performance_snapshots_owner_access on public.script_performance_snapshots;
create policy script_performance_snapshots_owner_access on public.script_performance_snapshots
for all
using (auth.uid() = user_id)
with check (auth.uid() = user_id);

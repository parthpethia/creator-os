-- 7) script_comparisons
-- Tracks a synchronous 4-mode comparative generation session.
create table if not exists public.script_comparisons (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users(id) on delete cascade,
  idea_id uuid not null references public.generated_ideas(id) on delete cascade,
  status text not null default 'generating', -- generating | completed | abandoned
  first_mode_viewed text,
  recommended_variant_id uuid, -- Reference to comparison_variants (added via alter table)
  recommendation_confidence numeric,
  selection_reason text,
  not_selected_reason text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Ensure new columns exist if the table was already created earlier
alter table public.script_comparisons add column if not exists recommendation_reason text;
alter table public.script_comparisons add column if not exists selected_variant_id uuid;
alter table public.script_comparisons add column if not exists last_mode_viewed text;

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

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'fk_recommended_variant') then
    alter table public.script_comparisons
      add constraint fk_recommended_variant
      foreign key (recommended_variant_id) references public.comparison_variants(id) on delete set null;
  end if;

  if not exists (select 1 from pg_constraint where conname = 'fk_selected_variant') then
    alter table public.script_comparisons
      add constraint fk_selected_variant
      foreign key (selected_variant_id) references public.comparison_variants(id) on delete set null;
  end if;
end $$;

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

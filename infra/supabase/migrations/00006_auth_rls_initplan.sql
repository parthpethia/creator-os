-- 00006_auth_rls_initplan.sql
-- Performance optimization: replace direct auth.uid() calls with (select auth.uid()) subqueries.
-- This enables Postgres to cache the result via initplan, significantly reducing overhead on RLS policies.

-- 1) public.users
drop policy if exists users_owner_access on public.users;
create policy users_owner_access on public.users
for all
using ((select auth.uid()) = id)
with check ((select auth.uid()) = id);

-- 2) public.creator_profiles
drop policy if exists creator_profiles_owner_access on public.creator_profiles;
create policy creator_profiles_owner_access on public.creator_profiles
for all
using ((select auth.uid()) = user_id)
with check ((select auth.uid()) = user_id);

-- 3) public.uploaded_scripts
drop policy if exists uploaded_scripts_owner_access on public.uploaded_scripts;
create policy uploaded_scripts_owner_access on public.uploaded_scripts
for all
using ((select auth.uid()) = user_id)
with check ((select auth.uid()) = user_id);

-- 4) public.generated_ideas
drop policy if exists generated_ideas_owner_access on public.generated_ideas;
create policy generated_ideas_owner_access on public.generated_ideas
for all
using ((select auth.uid()) = user_id)
with check ((select auth.uid()) = user_id);

-- 5) public.generated_scripts
drop policy if exists generated_scripts_owner_access on public.generated_scripts;
create policy generated_scripts_owner_access on public.generated_scripts
for all
using ((select auth.uid()) = user_id)
with check ((select auth.uid()) = user_id);

-- 6) public.script_performance_snapshots
drop policy if exists script_performance_snapshots_owner_access on public.script_performance_snapshots;
create policy script_performance_snapshots_owner_access on public.script_performance_snapshots
for all
using ((select auth.uid()) = user_id)
with check ((select auth.uid()) = user_id);

-- 7) public.script_comparisons
drop policy if exists script_comparisons_owner_access on public.script_comparisons;
create policy script_comparisons_owner_access on public.script_comparisons
for all
using ((select auth.uid()) = user_id)
with check ((select auth.uid()) = user_id);

-- 8) public.comparison_variants
drop policy if exists comparison_variants_owner_access on public.comparison_variants;
create policy comparison_variants_owner_access on public.comparison_variants
for all
using (
  comparison_id in (
    select id from public.script_comparisons where user_id = (select auth.uid())
  )
)
with check (
  comparison_id in (
    select id from public.script_comparisons where user_id = (select auth.uid())
  )
);

-- 9) public.usage_logs
drop policy if exists usage_logs_select_own on public.usage_logs;
create policy usage_logs_select_own on public.usage_logs
for select
using ((select auth.uid()) = user_id);

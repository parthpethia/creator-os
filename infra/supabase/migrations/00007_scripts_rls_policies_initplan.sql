-- 00007_scripts_delete_policy_initplan.sql
-- Performance optimization: replace direct auth.uid() calls with (select auth.uid()) subqueries.
-- Fixes the linter warning for the legacy/existing "public.scripts" table.

DO $$
BEGIN
    -- Check if the table exists in case it's a legacy table that might not be in all environments
    IF EXISTS (
        SELECT FROM pg_tables
        WHERE schemaname = 'public' AND tablename = 'scripts'
    ) THEN
        DROP POLICY IF EXISTS "Users can delete own scripts" ON public.scripts;
        
        CREATE POLICY "Users can delete own scripts" ON public.scripts
            FOR DELETE
            USING ((select auth.uid()) = user_id);

        DROP POLICY IF EXISTS "Users can view own scripts" ON public.scripts;

        CREATE POLICY "Users can view own scripts" ON public.scripts
            FOR SELECT
            USING ((select auth.uid()) = user_id);

        DROP POLICY IF EXISTS "Users can insert own scripts" ON public.scripts;

        CREATE POLICY "Users can insert own scripts" ON public.scripts
            FOR INSERT
            WITH CHECK ((select auth.uid()) = user_id);

        DROP POLICY IF EXISTS "Users can update own scripts" ON public.scripts;

        CREATE POLICY "Users can update own scripts" ON public.scripts
            FOR UPDATE
            USING ((select auth.uid()) = user_id)
            WITH CHECK ((select auth.uid()) = user_id);
    END IF;
END $$;

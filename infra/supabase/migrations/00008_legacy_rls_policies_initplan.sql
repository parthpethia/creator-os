-- 00008_legacy_rls_policies_initplan.sql
-- Performance optimization: replace direct auth.uid() calls with (select auth.uid()) subqueries.
-- Fixes linter warnings for legacy tables and removes duplicate policies on usage_logs.

DO $$
BEGIN

    ---------------------------------------------------------------------------
    -- public.hooks
    ---------------------------------------------------------------------------
    IF EXISTS (SELECT FROM pg_tables WHERE schemaname = 'public' AND tablename = 'hooks') THEN
        DROP POLICY IF EXISTS "Users can view own hooks" ON public.hooks;
        CREATE POLICY "Users can view own hooks" ON public.hooks FOR SELECT USING ((select auth.uid()) = user_id);

        DROP POLICY IF EXISTS "Users can insert own hooks" ON public.hooks;
        CREATE POLICY "Users can insert own hooks" ON public.hooks FOR INSERT WITH CHECK ((select auth.uid()) = user_id);

        DROP POLICY IF EXISTS "Users can update own hooks" ON public.hooks;
        CREATE POLICY "Users can update own hooks" ON public.hooks FOR UPDATE USING ((select auth.uid()) = user_id) WITH CHECK ((select auth.uid()) = user_id);

        DROP POLICY IF EXISTS "Users can delete own hooks" ON public.hooks;
        CREATE POLICY "Users can delete own hooks" ON public.hooks FOR DELETE USING ((select auth.uid()) = user_id);
    END IF;

    ---------------------------------------------------------------------------
    -- public.brand_voices
    ---------------------------------------------------------------------------
    IF EXISTS (SELECT FROM pg_tables WHERE schemaname = 'public' AND tablename = 'brand_voices') THEN
        DROP POLICY IF EXISTS "Users can view own brand voices" ON public.brand_voices;
        CREATE POLICY "Users can view own brand voices" ON public.brand_voices FOR SELECT USING ((select auth.uid()) = user_id);

        DROP POLICY IF EXISTS "Users can insert own brand voices" ON public.brand_voices;
        CREATE POLICY "Users can insert own brand voices" ON public.brand_voices FOR INSERT WITH CHECK ((select auth.uid()) = user_id);

        DROP POLICY IF EXISTS "Users can update own brand voices" ON public.brand_voices;
        CREATE POLICY "Users can update own brand voices" ON public.brand_voices FOR UPDATE USING ((select auth.uid()) = user_id) WITH CHECK ((select auth.uid()) = user_id);

        DROP POLICY IF EXISTS "Users can delete own brand voices" ON public.brand_voices;
        CREATE POLICY "Users can delete own brand voices" ON public.brand_voices FOR DELETE USING ((select auth.uid()) = user_id);
    END IF;

    ---------------------------------------------------------------------------
    -- public.creator_voice_embeddings
    ---------------------------------------------------------------------------
    IF EXISTS (SELECT FROM pg_tables WHERE schemaname = 'public' AND tablename = 'creator_voice_embeddings') THEN
        DROP POLICY IF EXISTS "Users can view own voice embeddings" ON public.creator_voice_embeddings;
        CREATE POLICY "Users can view own voice embeddings" ON public.creator_voice_embeddings FOR SELECT USING ((select auth.uid()) = user_id);

        DROP POLICY IF EXISTS "Users can insert own voice embeddings" ON public.creator_voice_embeddings;
        CREATE POLICY "Users can insert own voice embeddings" ON public.creator_voice_embeddings FOR INSERT WITH CHECK ((select auth.uid()) = user_id);

        DROP POLICY IF EXISTS "Users can update own voice embeddings" ON public.creator_voice_embeddings;
        CREATE POLICY "Users can update own voice embeddings" ON public.creator_voice_embeddings FOR UPDATE USING ((select auth.uid()) = user_id) WITH CHECK ((select auth.uid()) = user_id);

        DROP POLICY IF EXISTS "Users can delete own voice embeddings" ON public.creator_voice_embeddings;
        CREATE POLICY "Users can delete own voice embeddings" ON public.creator_voice_embeddings FOR DELETE USING ((select auth.uid()) = user_id);
    END IF;

    ---------------------------------------------------------------------------
    -- public.audience_personas
    ---------------------------------------------------------------------------
    IF EXISTS (SELECT FROM pg_tables WHERE schemaname = 'public' AND tablename = 'audience_personas') THEN
        DROP POLICY IF EXISTS "Users can view own audience personas" ON public.audience_personas;
        CREATE POLICY "Users can view own audience personas" ON public.audience_personas FOR SELECT USING ((select auth.uid()) = user_id);

        DROP POLICY IF EXISTS "Users can insert own audience personas" ON public.audience_personas;
        CREATE POLICY "Users can insert own audience personas" ON public.audience_personas FOR INSERT WITH CHECK ((select auth.uid()) = user_id);

        DROP POLICY IF EXISTS "Users can update own audience personas" ON public.audience_personas;
        CREATE POLICY "Users can update own audience personas" ON public.audience_personas FOR UPDATE USING ((select auth.uid()) = user_id) WITH CHECK ((select auth.uid()) = user_id);

        DROP POLICY IF EXISTS "Users can delete own audience personas" ON public.audience_personas;
        CREATE POLICY "Users can delete own audience personas" ON public.audience_personas FOR DELETE USING ((select auth.uid()) = user_id);
    END IF;

    ---------------------------------------------------------------------------
    -- public.usage_logs (Duplicate policy resolution)
    ---------------------------------------------------------------------------
    IF EXISTS (SELECT FROM pg_tables WHERE schemaname = 'public' AND tablename = 'usage_logs') THEN
        -- The modern policy is 'usage_logs_select_own' which is defined in 00005/00006.
        -- Drop the conflicting legacy one to resolve the multiple permissive policies warning.
        DROP POLICY IF EXISTS "Users can view own usage logs" ON public.usage_logs;

        -- Fix initplan for the legacy insert policy
        DROP POLICY IF EXISTS "Users can insert own usage logs" ON public.usage_logs;
        CREATE POLICY "Users can insert own usage logs" ON public.usage_logs FOR INSERT WITH CHECK ((select auth.uid()) = user_id);
    END IF;

END $$;
